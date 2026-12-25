"""Placed garden hardware and the ratings published to its control clients."""

from math import pi

import numpy as np

import connector_bin as cbin
from fittings import Fitting, Sprinkler
from hydraulic_losses import ATM_PA
from light_table_parts import _machine, _port
from room_parts import _box

SOIL_PROFILES = {
    "loam": {"label": "Loam", "infiltration_mm_s": .036, "capacity_mm": 12., "drain_mm_s": .018},
    "sand": {"label": "Sand", "infiltration_mm_s": .072, "capacity_mm": 6., "drain_mm_s": .041},
    "clay": {"label": "Clay", "infiltration_mm_s": .016, "capacity_mm": 17., "drain_mm_s": .007},
}
WEATHER_CARDS = {
    "clear": {"label": "Clear", "channel": "cloud", "value": .08},
    "overcast": {"label": "Overcast", "channel": "cloud", "value": .86},
    "rain": {"label": "Rain", "channel": "cloud", "value": .93, "rain_mm_h": 9.},
    "day": {"label": "High sun", "channel": "sun", "value": {"elevation_deg": 64, "azimuth_deg": 150}},
    "low-sun": {"label": "Low sun", "channel": "sun", "value": {"elevation_deg": 12, "azimuth_deg": 245}},
    "winter": {"label": "Winter", "channel": "season", "value": {"elevation_offset_deg": -22, "daylight": .74}},
    "summer": {"label": "Summer", "channel": "season", "value": {"elevation_offset_deg": 12, "daylight": 1.06}},
    "moon": {"label": "Moonlit night", "channel": "moon", "value": {"elevation_deg": 37, "azimuth_deg": 235, "relative_light": .075}},
}


def timing_button(machine, identity, kind, position, *, ink):
    """A labeled momentary control for a simulation's timing schedule."""
    from lab_instrument import push_button
    from print_labels import decal
    from room_parts import AXES

    x,y,face=position
    cap=push_button(identity,f"{kind}_dt",x,y,face,
                    {"pond_timing_control":kind,"box_axes":AXES},half=(.017,.012,.004))
    cap.material="cable-band-yellow"
    machine.parts.extend((cap,decal(f"{identity}.{kind}_dt_label",f"{kind.upper()} DT",
                                   (x,y-.027,face),(1,0,0),(0,0,1),.006,ink=ink)))


def soil_wheelbarrow():
    from dataclasses import asdict
    from blueprint_machine import fiber_port
    from geometry_feed import receiver_part
    import ic_parts
    from soil_profile_rows import board

    machine = _machine("soil-wheelbarrow", "Soil wheelbarrow", "A 150 litre soil cart with four region card slots.")
    tray = _box("soil-wheelbarrow.tray", (-.35,.46,-.40), (.35,.50,.42), "garden-leaf-light", role="wheelbarrow-tub",
                garden_control="soil", card_slots=4, capacity_l=150., initial_l=75.)
    machine.parts.append(tray)
    for side in (-1,1):
        s = "left" if side < 0 else "right"
        x = .34 * side
        machine.parts.extend((
            _box(f"soil-wheelbarrow.wall_{s}", (x-.018,.49,-.40), (x+.018,.67,.42), "garden-leaf-light", role="wheelbarrow-rim"),
            cbin._tube(f"soil-wheelbarrow.handle_{s}", [(x,.19,-.50),(x,.41,-.22),(x,.43,.42),(x,.62,.93)],
                       .024,"galvanized-steel",role="wheelbarrow-frame"),
            cbin._tube(f"soil-wheelbarrow.leg_{s}", [(x,.42,.11),(x,.035,.37),(x,.42,.55)],
                       .020,"galvanized-steel",role="wheelbarrow-leg"),
            cbin._tube(f"soil-wheelbarrow.grip_{s}", [(x,.56,.77),(x,.62,.95)],
                       .030,"black-nylon",role="wheelbarrow-grip"),
        ))
    for name,z in (("front",-.40),("rear",.42)):
        machine.parts.append(_box(f"soil-wheelbarrow.{name}", (-.35,.49,z-.016), (.35,.67,z+.016),
                                  "garden-leaf-light",role="wheelbarrow-rim"))
    machine.parts.append(cbin._lathe("soil-wheelbarrow.wheel",(-.05,.185,-.48),(1,0,0),
                          [(0,0),(0,.135),(.02,.185),(.08,.185),(.10,.135),(.10,0)],
                          "black-nylon",role="wheelbarrow-wheel"))
    machine.parts.append(cbin._lathe("soil-wheelbarrow.load",(0,.50,0),(0,1,0),
                          [(0,.35),(.10,.31),(.20,.19),(.25,.075),(.25,0)],
                          "yard-subsoil",role="loose-soil",garden_load=True))
    machine.parts.append(_box("soil-wheelbarrow.card_panel",(-.16,.62,.435),(.26,.76,.49),
                              "black-nylon",role="wheelbarrow-card-panel"))
    timing_button(machine,machine.identity,"soil",(.221,.680,.491),ink="pad-white")
    machine.parts.append(receiver_part("soil-wheelbarrow.geometry-board","soil-wheelbarrow.geometry_updates",
                                       "soil",(.063,.641,.446),(.142,.714,.451)))
    fiber_port(machine,"geometry_updates",(.112,.675,.435),(0,0,-1),"geometry_soil_in")
    for slot in range(4):
        x = -.111+slot*.074
        identity = f"soil-wheelbarrow.slot_{slot+1}"
        circuit = _box(identity+".board", (x-.034,.638,.488), (x+.034,.727,.498),
                       "fr4-laminate", pcb_machine=asdict(board()), soil_profile_slot=slot)
        socket, seat = ic_parts.zif(identity+".socket", (x,.678,.498), (1.,0.,0.), (0.,0.,1.),
                                    pins=24, locked=False)
        card = ic_parts.dip(identity+".card", ic_parts.seat_at(seat,ic_parts.ROW_DIP_PINS),
                            (1.,0.,0.), (0.,0.,1.), pins=ic_parts.ROW_DIP_PINS, marking=f"SOIL {slot+1}")
        socket[0].attributes["exposed_chip_socket"] = {
            "board": circuit.identity, "chip": card[0].identity, "label": f"Soil card slot {slot+1}"}
        machine.parts.extend((circuit,*socket,*card))
    return machine


def irrigation_meter():
    from blueprint_machine import fiber_port
    from geometry_feed import receiver_part

    machine = _machine("irrigation-meter", "Irrigation water meter", "Inline regulator, pulse meter and isolation valve.")
    body = _box("irrigation-meter.body", (-.18,-.08,-.048), (.18,.08,.048), "galvanized-steel", role="water-meter",
                garden_control="water-meter", rated_l_s=.19, regulated_kpa=120., fluid="water", fluid_volume_l=.12)
    _port(body,"inlet","water",(-.18,0,0),(-1,0,0),.008,role="water-meter-in")
    _port(body,"outlet","water",(.18,0,0),(1,0,0),.008,role="water-meter-out")
    machine.parts.extend((body,
        _box("irrigation-meter.face", (-.125,-.037,.048), (.125,.047,.057), "white-enamel", role="water-meter-face"),
        _box("irrigation-meter.register", (-.066,-.014,.057), (.089,.023,.061), "black-nylon", role="water-meter-register"),
        cbin._tube("irrigation-meter.valve", [(-.11,.065,.076),(-.11,.16,.076)], .018,
                   "cable-band-red",role="isolation-valve"),
        receiver_part("irrigation-meter.geometry-board","irrigation-meter.geometry_updates",
                      "irrigation",(-.125,-.045,-.035),(-.051,.027,-.031)),
    ))
    fiber_port(machine,"geometry_updates",(-.086,0,-.048),(0,0,-1),"geometry_irrigation_in")
    return machine


def irrigation_page_contract(meter, pipe, regions):
    """Publish the circuit's hose loss curve and the installed regulator ratings."""
    fitting = Fitting(hose_length_m=pipe["route_length_m"])
    area = pi * pipe["radius"]**2
    # For a fixed hose and water density, Fitting.flow_kg_s is linear in sqrt(delta P).
    # Sprinkler uses one litre per kg of water at the same nominal density.
    return {
        "part": meter["identity"], "position": meter["reference_position"], "circuit": pipe["circuit_identity"],
        "pipe": pipe["identity"], "regions": regions, "rated_l_s": meter["rated_l_s"],
        "regulated_kpa": meter["regulated_kpa"], "min_kpa": (Sprinkler().min_pressure_pa-ATM_PA)/1000,
        "flow_coefficient": fitting.flow_kg_s(1000, "water", area),
    }


def roof_weather_station(roof, grade):
    """Service landing outside the rear eave with a fixed access ladder."""
    from dataclasses import asdict

    import ic_parts
    from weather_rows import STAGES, board

    machine = _machine("roof-weather-station", "PV weather station", "Service landing with four environmental card bays.")
    center = np.asarray(roof["reference_position"])
    across, _, slope = np.asarray(roof["box_axes"])
    end = center - np.sign(slope[2])*slope*roof["body_half_extent_m"][2]
    x, y, z = end - .07*across
    floor = y-.04
    # Leave a climbable approach behind the garden divider, with the deck
    # reaching the top of the ladder while leaving the centre unobstructed.
    deck = _box("roof-weather-station.landing", (x-.64,floor-.10,z-1.84), (x+.64,floor,z+.08),
                "galvanized-steel", role="pv-service-platform", service_platform=True)
    machine.parts.append(deck)
    ladder_z = z-1.91
    for side in (-1,1):
        edge = x+side*.37
        machine.parts.append(cbin._tube(f"roof-weather-station.ladder_rail_{side}",
                             [(edge,grade,ladder_z),(edge,floor+1.0,ladder_z)],.028,
                             "galvanized-steel",role="service-ladder"))
        machine.parts.append(cbin._tube(f"roof-weather-station.guard_{side}",
                             [(x+side*.60,floor,z-1.77),(x+side*.60,floor+.90,z-1.77),
                              (x+side*.60,floor+.90,z+.03),(x+side*.60,floor,z+.03)],
                             .024,"galvanized-steel",role="platform-guard"))
        # mesh under the tubes, from the deck up: the sides, and the front either side of the ladder
        machine.parts.append(_box(f"roof-weather-station.guard_mesh_{side}",(x+side*.60-.005,floor,z-1.80),
                                  (x+side*.60+.005,floor+.93,z+.06),"steel-mesh",role="platform-guard"))
        a,b=sorted((x+side*.40,x+side*.60))
        machine.parts.append(_box(f"roof-weather-station.guard_mesh_front_{side}",(a,floor,z-1.80),
                                  (b,floor+.93,z-1.79),"steel-mesh",role="platform-guard"))
    machine.parts.append(_box("roof-weather-station.guard_mesh_rear",(x-.60,floor,z+.05),(x+.60,floor+.93,z+.06),
                              "steel-mesh",role="platform-guard"))
    for index,rung in enumerate(np.arange(grade+.26,floor+.03,.29)):
        machine.parts.append(cbin._tube(f"roof-weather-station.rung_{index}",[(x-.37,rung,ladder_z),(x+.37,rung,ladder_z)],
                             .018,"black-nylon",role="service-ladder-rung"))
    cabinet = _box("roof-weather-station.panel",(x-.25,floor+.72,z-.04),(x+.25,floor+1.26,z+.10),
                   "galvanized-steel",role="roof-weather-panel",garden_control="weather",card_slots=4,
                   climb_from=[x,grade+1.65,ladder_z-.33],climb_to=[x,floor+1.65,z-1.44],
                   climb_target=[x,grade+1.30,ladder_z])
    machine.parts.append(cabinet)
    for slot, stage in enumerate(STAGES):
        xx=x+(slot-1.5)*.112
        name=f"roof-weather-station.{stage}"
        circuit=_box(name+".board",(xx-.049,floor+.83,z-.045),(xx+.049,floor+1.13,z-.039),
                     "fr4-laminate",role="pcb-slot",pcb_machine=asdict(board(stage)),weather_socket=stage)
        socket,seat=ic_parts.zif(name+".socket",(xx,floor+1.02,z-.045),(-1.,0.,0.),(0.,0.,-1.),
                                 pins=24,locked=False)
        card=ic_parts.dip(name+".insert",ic_parts.seat_at(seat,ic_parts.ROW_DIP_PINS),
                          (-1.,0.,0.),(0.,0.,-1.),pins=ic_parts.ROW_DIP_PINS,marking=stage.upper())
        socket[0].attributes["exposed_chip_socket"]={"board":circuit.identity,"chip":card[0].identity,
                                                    "label":f"Roof {stage} slot"}
        machine.parts.extend((circuit,*socket,*card))
    machine.parts.extend(weather_vane(np.array([x+.50,floor,z-.10])))
    return machine


def weather_vane(foot, heading_deg=0.):
    """The weather vane on the station's landing: a mast, a cardinal cross (a knob at its north end, turned by the
    property heading so north points north in the scene) and an arrow. Its aim point opens the vane's page."""
    foot = np.asarray(foot, dtype=float)
    top = foot + (0., 1.55, 0.)
    mast = cbin._tube("roof-weather-station.vane.mast", [tuple(foot), tuple(top+(0.,.22,0.))], .016,
                      "galvanized-steel", role="weather-vane", weather_vane=True,
                      vane_face=(foot+(0.,1.20,0.)).tolist(), vane_pivot=top.tolist(), vane_heading_deg=heading_deg)
    # A bearing B in the house frame lies at x = -sin(B - heading), z = cos(B - heading): north and east from that.
    h = np.radians(heading_deg)
    north = np.array([np.sin(h), 0., np.cos(h)])
    east = np.array([-np.cos(h), 0., np.sin(h)])
    parts = [mast]
    for name, axis in (("north_south", north), ("east_west", east)):
        parts.append(cbin._tube(f"roof-weather-station.vane.{name}", [tuple(top-.24*axis), tuple(top+.24*axis)], .007,
                                "galvanized-steel", role="weather-vane-cross", vane_member=True))
    parts.append(_box("roof-weather-station.vane.north_knob", tuple(top+.24*north-.018), tuple(top+.24*north+.018),
                      "black-nylon", role="weather-vane-north", vane_member=True))
    arrow = top + (0., .16, 0.)
    parts.append(cbin._tube("roof-weather-station.vane.arrow", [tuple(arrow-.20*north), tuple(arrow+.26*north)], .009,
                            "black-nylon", role="weather-vane-arrow", vane_member=True))
    return parts


def generator_control(part):
    """Read the incumbent power canvas's start law for the Studio switch."""
    from power_chain_law import LAW, PARAMS, s
    start = next(eq.rhs for eq in LAW.system if eq.lhs == s("gen_run"))
    modes = part["control_positions"]
    rows = [
        {"label": label, "running": bool(start.subs({s(name):value for name,value in
         (PARAMS | {"gen_mode":index}).items()}))}
        for index,label in enumerate(modes)
    ]
    return {"part":part["identity"],"position":part["reference_position"],"setting":part["law_column"],
            "modes":rows,"initial":int(PARAMS["gen_mode"])}
