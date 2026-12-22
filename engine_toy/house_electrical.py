"""Residential service topology and slow standalone power laws."""

from pathlib import Path

UTILITY_ROOMS = {
    "photo_studio", "dark_studio", "kitchen", "living_room", "bathroom", "bedroom_west",
    "bedroom_east", "master_bedroom", "garage", "office", "vestibule", "master_bath",
}
STUDIO_ROOMS = {"photo_studio", "dark_studio"}
PANEL_LABELS = {
    "branch-transfer": "Generator room transfer switch",
    "barn-panel": "Barn breaker box",
    "woodshop-panel": "Woodshop breaker box",
    "studio-panel": "Studio inset breaker panel",
    "house-branch-panel": "Generator room breaker panel",
    "utility-junction": "Generator room utility junction",
    "clinical-panel": "Clinical lab - service only",
}
METER_PART = "outdoor_meter/utility-meter.base"
GENERATOR_PART = "generator/contents/generator/generator.switch"
SERVICE_PART = "electrical/service-disconnect.body"
TRANSFER_PART = "generator/contents/transfer/transfer-switch.board"
BRANCH_DEFAULTS = {"garage": 0., "clinical_lab": 0., "photo_studio": 0., "dark_studio": 0.}


def install_transformers(machine, panels, rooms):
    """Isolated, separately addressable card supplies beside their rack feeds."""
    from connector_bin import _box

    for room,panel,normal,shift in (
        ("photo_studio","studio-panel",(1,0,0),(0,-.20,.54)),
        ("clinical_lab","clinical-panel",(0,0,1),(.55,-.06,0)),
        ("equipment","house-branch-panel",(0,0,1),(3.08,-1.27,-.13)),
    ):
        if panel not in panels or room not in rooms:
            continue
        at=tuple(a+b for a,b in zip(panels[panel],shift))
        axes=((0,0,-1),(0,1,0),(1,0,0)) if room=="photo_studio" else ((1,0,0),(0,1,0),(0,0,1))
        key=f"transformer-{room}"
        machine.parts.append(_box(f"{key}.body",at,(.155,.128,.072),axes,"galvanized-steel",
                                  role="isolation-transformer",home_room=room,
                                  electrical_transformer={"room":room,"branch":"studio-lighting" if room=="photo_studio" else f"{room}-receptacles",
                                    "normal":normal,"rated_v":12.,"rated_a":2.,"efficiency":.86,
                                    "card":"transformer/winding-model"}))
        face=tuple(v+.077*n for v,n in zip(at,normal))
        slot=tuple(v-.057*axis for v,axis in zip(face,axes[1]))
        machine.parts.append(_box(f"{key}.card_slot",slot,(.078,.012,.008),axes,"fr4-laminate",
                                  role="pcb-slot",transformer_card_slot=key))


# One ganged transfer output per house destination box, in faceplate order.
# "service" panels are not on the house switch: each has its own transformer
# on the estate backbone (mv_backbone), and the grotto chip lab's reserve is
# the backbone's capped three-phase stub, not a feeder from this switch.
FEEDERS = (
    ("barn","Barn","barn-panel","service"),
    ("woodshop","Woodshop","woodshop-panel","service"),
    ("downstairs","Downstairs","house-branch-panel","transfer"),
    ("upstairs","Upstairs","studio-panel","utility"),
)


def panel_feeders(branches):
    used={b["panel"] for b in branches}
    return [{"id":key,"label":label,"panel":panel,"feed":feed,
             "selector":"electrical/branch-transfer."+key}
            for key,label,panel,feed in FEEDERS if not panel or panel in used]


def distribution(rooms):
    """Breakers are downstream of the destination panel's single supply line."""
    branches = []
    for key in rooms:
        if key in ("barn","woodshop"):
            panel = key+"-panel"
        elif key in ("clinical_lab","clinical_service_bay"):
            panel = "clinical-panel"
        else:
            panel = "studio-panel" if key in UTILITY_ROOMS or key=="bedroom_stairwell" else "house-branch-panel"
        branches.append({
            "id": f"{key}-receptacles", "room": key, "label": key.replace("_", " ").title(),
            "panel":panel,
            "amps": 20. if key in {"garage","kitchen","clinical_lab","laundry","equipment"} else 15.,
            "meter_w": BRANCH_DEFAULTS.get(key, 60.), "card": f"room-power/{key}",
        })
    branches.extend((
        {"id":"exterior-receptacles","room":"exterior","label":"Outside","panel":"studio-panel",
         "amps":20.,"meter_w":0.,"card":"room-power/exterior"},
        {"id":"studio-lighting","room":"","label":"Studio supplied lights","panel":"studio-panel",
         "amps":15.,"meter_w":180.,"card":""},
    ))
    for b in branches:
        if b["room"] in {"bathroom","laundry","garage","barn","woodshop"}:
            b["gfci"]="breaker"
        elif b["room"] in {"kitchen","master_bath","exterior"}:
            b["gfci"]="outlet"
    return branches


def register_distribution(document, branches, positions, layouts, rated, load_supply, feeders):
    """Service ownership and source ratings shared by the model and the game."""
    nodes = {node["identity"]:node for node in document["nodes"]}
    panel_rows = []
    switch_controls=[]
    for panel, at in positions.items():
        part = f"electrical/{panel}.body"
        node = nodes[part]
        if panel=="utility-junction":
            continue
        if panel!="branch-transfer":
            node["power_panel"] = panel
        half = [sum(abs(axis[i])*extent for axis,extent in zip(node["box_axes"],layouts[panel]))+.035
                for i in range(3)]
        if panel=="branch-transfer":
            switch_controls.append({"id":panel,"part":part,"label":PANEL_LABELS[panel],
                "position":list(at),"half":half,"normal":node["box_axes"][2]})
            continue
        panel_rows.append({"id":panel,"part":part,"label":PANEL_LABELS[panel],"position":list(at),
                           "half":half,"normal":node["box_axes"][2],"amps":rated[panel],
                           "service_only":panel=="clinical-panel"})
    controls = {"meter":(METER_PART,"Utility meter",(-1,0,0)),
                "generator":(GENERATOR_PART,"Generator start selector",(0,0,1))}
    devices = [{"id":id,"part":part,"label":label,"normal":normal,
                "position":nodes[part]["reference_position"],"half":[.15,.21,.15]}
               for id,(part,label,normal) in controls.items() if part in nodes]
    if len(devices)!=len(controls):
        raise ValueError("The house power service needs its placed meter and generator switch")
    for branch in branches:
        if "outlet_at" in branch:
            devices.append({"id":"outlet/"+branch["id"],"label":branch["label"]+" outlet",
                            "part":branch["outlet_part"],"normal":branch["outlet_normal"],
                            "position":branch["outlet_at"],"half":[.045,.065,.045]})
    document["house_electrical"] = {
        "schema":"house-electrical-v1","panels":panel_rows,"branches":branches,"feeders":feeders,
        "controls":devices+switch_controls,"light_branches":load_supply,
        "utility_amps":200.,"inverter_w":3000.,"battery_wh":4800.,
    }
    document["house_electrical"]["transformers"] = [
        {"id":key.removesuffix(".body"),"part":key,"position":node["reference_position"],
         "half":[sum(abs(axis[i])*extent for axis,extent in
                 zip(node["box_axes"],node["body_half_extent_m"]))+.035 for i in range(3)],
         **node["electrical_transformer"]}
        for key,node in nodes.items() if node.get("electrical_transformer")
    ]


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
        if node.get("light_branch") in nominal:
            circuit = node["light_branch"]
        elif room in STUDIO_ROOMS:
            circuit = "studio-lighting"
        elif room in by_room:
            circuit = by_room[room]["id"]
        else:
            continue
        scope = part.rpartition("/")[0]
        lights[scope] = circuit
        nominal[circuit] += node.get("light_load_w", 14. if room not in STUDIO_ROOMS else 45.)
    for row in branches:
        if nominal[row["id"]]:
            row["meter_w"] = nominal[row["id"]]
    return lights


def connect_equipment_rack_feeds(document, branches):
    """Connect the room breaker, existing duplexes, and rack inlet cords."""
    branch = next((row for row in branches if row["room"]=="equipment"),None)
    if branch is None:
        return
    nodes = {node["identity"]:node for node in document["nodes"]}
    feeds = [node for node in nodes.values() if node.get("rack_wall_feed")]
    if not feeds:
        return

    def connect(name,source,target,jacket=None):
        if source not in nodes or target not in nodes:
            raise ValueError(f"Equipment rack feed {name} has an unplaced endpoint")
        for conductor in ("line","neutral","protective-earth"):
            document["edges"].append({
                "identity":f"home-service/equipment/{name}/{conductor}",
                "a":source,"b":target,"in_view":False,"constraint":"electrical-service",
                "transport_domain":"electrical","circuit_identity":branch["id"],
                "conductor":conductor,**({"jacket":jacket} if jacket else {}),
            })

    for cord in feeds:
        feed = cord["rack_wall_feed"]
        prefix = cord["identity"].rsplit("/",2)[0]
        outlet,inlet = (f"{prefix}/{feed[key]}" for key in ("outlet","inlet"))
        rack = inlet.rsplit("/",2)[0]
        port = outlet.rsplit(".",1)[-1]
        connect(f"{rack}/{port}/branch",branch["part"],outlet)
        connect(f"{rack}/{port}/inlet",outlet,inlet,cord["identity"])
        for subcord in nodes.values():
            if not (subcord["identity"].startswith(rack+"/") and
                    subcord["identity"].endswith(".ups_cord")):
                continue
            part = subcord["identity"].rsplit("/",1)[-1]
            strip = "power_strip" if part.startswith("power-strip.") else part.split(".",1)[0].replace("-","_")
            strip_part = part.removesuffix(".ups_cord") + ".body"
            ups_outlet = f"{rack}/{subcord['fed_from']}"
            connect(f"{rack}/ups/{strip}",inlet,ups_outlet)
            connect(f"{rack}/{strip}",ups_outlet,f"{rack}/{strip}/{strip_part}",
                    subcord["identity"])


def rack_connections(document):
    """Read the installed strip circuits from the house's routed power cords."""
    from power_strip_law import PARAMS
    from rack_power import _copper, _role, inlet_admittance

    nodes = {node["identity"]: node for node in document["nodes"]}
    strips = {name.rsplit("/", 1)[0]: {"id": name, "branch": f"{node['room_id']}-receptacles",
                                     "parameters": {**PARAMS, **node["law"]["parameters"]}, "outlets": []}
              for name, node in nodes.items() if (node.get("law") or {}).get("module") == "power_strip_law"}
    contacts = {port["identity"]: node for node in nodes.values() for port in node.get("ports", ())
                if _role(port) in ("mains-output-line", "mains-input-line")}

    def connected(part, scope):
        for port in part.get("ports", ()):
            target = port.get("connected_to")
            if target and (node := contacts.get(target) or contacts.get(f"{scope}/{target}")):
                return node
        return None

    for run in document["edges"]:
        if run.get("transport_domain") != "electrical" or not run.get("conductors"):
            continue
        scope = run["a"].rsplit("/", 2)[0]
        ends = [connected(nodes[part], scope) for part in (run["a"], run["b"]) if part in nodes]
        inlet = next((end for end in ends if end and (end.get("law") or {}).get("module") == "mains_inlet_law"), None)
        socket = next((end for end in ends if end and "outlet" in end), None)
        if not inlet or not socket:
            continue
        strip = strips.get(socket["identity"].rsplit("/", 1)[0])
        if strip is None:
            continue
        index = socket["outlet"]
        if any(outlet["index"] == index for outlet in strip["outlets"]):
            raise ValueError(f"Two cords occupy {socket['identity']}")
        for core in ("line", "neutral"):
            strip["parameters"][f"outlet_{index}_{core}_ohm"] = _copper(run, core)
        strip["outlets"].append({"index": index, "owner": inlet["identity"].rsplit("/", 1)[0],
                                 "admittance": inlet_admittance(inlet["law"])})
    return [strip for strip in strips.values() if strip["outlets"]]


def compile_rack_strip(directory):
    """Build the authored strip's nodal solve as one native power tick."""
    import power_strip_law
    from light_thermal import _compile

    artifact = _compile(power_strip_law.scalar_mains_law(), "house_rack_strip", directory)
    return {"library": artifact.library_path.name, "entry": artifact.name,
            "inputs": {field: power_strip_law.PARAMS[field] for field in artifact.input_names},
            "outputs": artifact.output_names}


def compile_service(directory, *, solar_a=0., detector_board=None):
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
    demand_w = s("actual_utility_branch_w") + Piecewise((s("source_w"),Eq(s("source"),0)),(0,True))
    battery = s("battery_soc") + s("bank_ocv")*s("bank_a")*s("dt")/(3600*s("battery_wh"))
    # Only residual PV after the existing charge law can reach the meter.
    # A future grid-parallel generator must supply measured AC at this boundary.
    grid = (s("mains_v")>105) & Eq(s("source"),0) & (s("contract_active")>.5)
    pv_spare = Max(0,s("pv_available_a")-s("pv_charge_a"))*s("bank_ocv")
    solar_ac = Min(s("inverter_limit_w"),pv_spare*s("inverter_eff"))
    offered = Piecewise((solar_ac+Max(0,s("merchant_generator_w")),grid),(0,True))
    utility_w = Max(0,demand_w-offered)
    exported = Min(Max(0,offered-demand_w),Max(0,s("contract_limit_a")*s("mains_v")))
    sold = exported*s("dt")/3.6e6
    meter = {"export_w":exported, "export_kwh_next":s("export_kwh")+sold,
             "credit_next":s("export_credit")+sold*s("contract_rate"),
             "utility_w":utility_w,"utility_kwh_next":s("utility_kwh")+utility_w*s("dt")/3.6e6,
             "battery_soc_next":Min(1,Max(0,battery)),"bank_ocv_next":41.6+12.8*Min(1,Max(0,battery))}
    v = s("room_v")
    card = s("room_card") > .5
    demand = Piecewise((s("room_card_w")/Max(1,v),card & (v>=96)),
                       (0,card), (s("room_meter_w")*v/NOMINAL_V**2,True))
    room = {"room_amps":demand,"room_watts":v*demand,
            "room_trip":Piecewise((1,demand>s("room_limit_a")),(0,True))}
    # Board load arrives as an addressable contract, not as a high-rate signal.
    # Timing is occupied wall seconds per elapsed second, and retained fields
    # are converted to conductance so more live data means less impedance.
    secondary = s("secondary_nominal_v")
    effort = Min(1,Max(0,s("work_fraction")))
    footprint = Min(1,Max(0,s("field_bytes")/67_108_864))
    requested = Max(0,s("analog_amps"))+.55*effort+.025*secondary*footprint
    limit = s("secondary_limit_a")
    unloaded = Piecewise((secondary*Min(1,s("primary_v")/120),s("primary_v")>=85),(0,True))
    current_limit = Min(1,limit/Max(requested,0.000001))
    resistance = Piecewise((.82,s("winding_card")>.5),(.11,True))
    rail = Max(0,unloaded*current_limit-resistance*Min(limit,requested))
    supply_a = Piecewise((Min(limit,requested),rail>0),(0,True))
    transformer = {
        "secondary_v":rail,"secondary_a":supply_a,
        "secondary_load_ohm":rail/Max(supply_a,.000001),
        "primary_w":rail*supply_a/Max(s("efficiency"),.01),
    }
    defaults = {**PARAMS,"pv_available_a":solar_a,"inverter_limit_w":3000.,
                "battery_wh":4800.,"battery_soc":.75}
    directory=Path(directory)
    existing = stage_laws()
    equations = {name:existing[name] for name in ("start","transfer","supply")}
    equations.update({name:tuple(Eq(s(key),value,evaluate=False) for key,value in expressions.items())
                      for name,expressions in (("feeder",feeder),("meter",meter),("room",room),
                                               ("transformer",transformer))})
    from gaussian_current import detector, law
    board=detector() if detector_board is None else detector_board
    pickup=board.chips()["pickup"]
    if pickup.kind!="sympy" or pickup.source!="gaussian_current.law":
        raise ValueError("Unexpected program on the current detector board")
    equations[board.name]=law()
    result = {}
    for name, rows in equations.items():
        native = _compile(rows,"house_power_"+name.replace("-","_"),directory,passthrough=True)
        if name==board.name:
            pins=pickup.pins
            for direction,columns in (("in",native.input_names),("out",(*native.output_names,*native.passthrough))):
                if {p.name for p in pins if p.direction==direction}!=set(columns):
                    raise ValueError(f"Detector {direction} pins disagree with compiled law")
        result[name] = {"library":native.library_path.name,"entry":native.name,
                        "inputs":{field:defaults.get(field,0.) for field in native.input_names},
                        "outputs":native.output_names,
                        # an output that is an input unchanged: the law row copies it ({output: input})
                        "passthrough":native.passthrough}
    return result
