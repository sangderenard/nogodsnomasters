"""The estate's own 12.47 kV three-phase backbone, overhead and in-ground.

The city now delivers medium voltage at one service point. Everything past it
is the estate's: a primary metering pole with the utility's air-break switch,
our recloser and its interconnection relay, then three wood poles crossing the
back yard. Each building gets its own transformer, in one of two forms that
the catalogue offers side by side:

* overhead: a single-phase can hung on a pole below its fused cutout, its
  secondary carried down the pole and underground to the building's panel;
* in ground: a pad-mount transformer on a concrete pad, fed by medium-voltage
  cable in conduit from a pole riser or a neighbouring pad (loop feed), with
  precast vaults (ground boxes) where cable is spliced, parked or capped.

Dimensions are real equipment classes: 40 ft class 3 poles set 6 ft deep,
8 ft crossarms, 15 kV pin insulators and cutouts, 1/0 ACSR primary, 15 kV
1/0 Al EPR concentric-neutral cable in 3 in conduit 0.9 m deep.
"""
import math

import numpy as np

import connector_bin as cbin
from light_table_parts import _machine, _port
from light_table_scene import Placement
from machines import MachineLine
from pvc_parts import pipe_route


PRIMARY_LINE_V = 12_470.0
PRIMARY_PHASE_V = PRIMARY_LINE_V/math.sqrt(3.0)

POLE_LENGTH_M = 12.19          # 40 ft
POLE_SETTING_M = 1.83          # 6 ft in the ground
POLE_TOP_R = .109              # class 3: 27 in top circumference
POLE_BUTT_R = .165
ARM_HALF = (1.22, .046, .058)  # 8 ft x 3-5/8 x 4-5/8 in
ACSR_1_0_R = .01011/2          # "Raven"
MV_CABLE_R = .0305/2           # 15 kV 1/0 Al EPR, 133 % insulation, concentric neutral
MV_CONDUIT_BORE = .0779        # 3 in schedule 40
MV_DEPTH = .91

# kVA, tank radius, tank height (m): ANSI pole-type cans
CAN = {25: (.229, .76), 50: (.254, .89), 75: (.279, 1.02)}
# kVA, half extents (m) of the cabinet: ANSI pad-mounts, single and three phase
PADMOUNT = {(1, 50): (.46, .43, .51), (3, 500): (.93, .66, .81)}

POLE_SITES = {"city-pole": (-5.25, -6.85), "pole-1": (-4.0, -15.6),
              "pole-2": (13.0, -15.6), "pole-3": (24.0, -15.6)}


def sodium_luminaire():
    """S55 cobra-head luminaire with an upward-facing peanut photocontrol."""
    import sodium_lamp_law

    m = _machine("sodium-s55", "150 W high-pressure sodium luminaire",
                 "120 V HID ballast, ignitor, power-factor capacitor and dusk photocontrol.")
    axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    m.parts.append(cbin._tube("arm", [(0, 0, .12), (0, .12, .75), (0, .40, 1.50)],
                              .035, "galvanized-steel", role="luminaire-arm"))
    def box(name, at, half, material, role, **fields):
        part = cbin._box(name, at, half, axes, material, role=role, **fields)
        m.parts.append(part)
        return part
    box("housing", (0, .44, 1.68), (.185, .085, .32), "aluminium", "luminaire-housing")
    box("reflector", (0, .35, 1.78), (.155, .008, .22), "aluminium", "reflector")
    box("ballast", (-.095, .42, 1.49), (.048, .032, .052), "steel-plate", "magnetic-ballast",
        component={"type":"HX-HPF", "ansi":"S55", "input_v":120, "frequency_hz":60, "rated_w":150})
    box("capacitor", (.075, .42, 1.48), (.03, .035, .035), "aluminium", "power-factor-capacitor",
        component={"type":"ACG309", "capacitance_f":14e-6, "rated_v":280})
    box("ignitor", (.085, .42, 1.57), (.02, .025, .024), "polypropylene-black", "pulse-ignitor",
        component={"type":"BVS-006-A", "pulse_v_estimate":2500})
    box("photocontrol_relay", (0, .52, 1.50), (.032, .023, .027), "black-nylon", "photocontrol-relay")
    box("photoresistor", (0, .548, 1.50), (.016, .003, .012), "porcelain-insulator", "illuminance-sensor",
        sensor={"quantity":"illuminance_lux", "direction":[0,1,0], "column":"local_illuminance_lux"})
    box("peanut_cover", (0, .56, 1.50), (.038, .012, .033), "clear-glass", "photocontrol-window")
    box("socket", (0, .30, 1.58), (.036, .03, .034), "porcelain-insulator", "lamp-socket")
    m.parts.append(cbin._lathe("arc_tube", (0, .28, 1.62), (0, 0, 1),
        [(0, 0), (0, .018), (.19, .018), (.19, 0)], "sodium-arc-envelope", role="emitter",
        emitter={"profile":"sodium_vapor_hps", "light_group":"arc", "column":"light_relative"},
        lamp={"ansi":"S55", "rated_w":150, "rated_v":55, "rated_lumens":16000},
        light_load_w=170., light_branch="exterior-receptacles",
        law={"module":"sodium_lamp_law", "stages":list(sodium_lamp_law.stage_laws()),
             "rows":"step", "params":sodium_lamp_law.PARAMS.copy()}))
    for name, a, b in (("switched_line", "photocontrol_relay", "ballast"),
                       ("arc_feed", "ballast", "socket"), ("arc", "socket", "arc_tube"),
                       ("capacitor", "ballast", "capacitor"), ("ignition", "ignitor", "socket"),
                       ("sensor", "photoresistor", "photocontrol_relay")):
        m.lines.append(MachineLine(name, a, b, constraint="electrical-service", radius=.001,
                                   circuit_identity="sodium-s55", material="copper",
                                   attributes={"in_view":False,"transport_domain":"electrical"}))
    _port(m.parts[0], "supply", "mains", (0,0,.12), (0,0,-1), .008, role="120 V luminaire supply")
    return m


def pole_lamp_placements(grade):
    for name, (x,z) in POLE_SITES.items():
        room = "west_courtyard" if name == "city-pole" else "private_garden"
        lamp = sodium_luminaire()
        for part in lamp.parts:
            part.attributes["home_room"] = room
        yield Placement(f"{name}-sodium", lamp, (x,grade+7.0,z))


def _pole(m, key, base, grade, toward, *, owner="estate"):
    """A wood pole with its crossarm square to the line through `toward`."""
    x, z = base
    bottom, top = grade-POLE_SETTING_M, grade-POLE_SETTING_M+POLE_LENGTH_M
    profile = [(0, 0), (0, POLE_BUTT_R), (POLE_LENGTH_M, POLE_TOP_R), (POLE_LENGTH_M, 0)]
    body = cbin._lathe(f"{key}.body", (x, bottom, z), (0, 1, 0), profile, "studio-oak",
                       role="distribution-pole", pole_owner=owner, pole_class="3",
                       pole_length_m=POLE_LENGTH_M, setting_depth_m=POLE_SETTING_M, segments=24,
                       mass_kg=760.)
    line = np.array((toward[0]-x, 0., toward[1]-z))
    line /= np.linalg.norm(line)
    across = np.array((line[2], 0., -line[0]))
    arm_y = top-.30
    axes = (across, (0, 1, 0), line)
    arm = cbin._box(f"{key}.crossarm", (x, arm_y, z), ARM_HALF, axes, "pine-framing",
                    role="crossarm", mass_kg=25.)
    m.parts.extend((body, arm))
    # A and C on the arm, B on the pole-top pin, the neutral on a rack below.
    phases = {"A": np.array((x, arm_y+.10, z))-across*1.07,
              "C": np.array((x, arm_y+.10, z))+across*1.07,
              "B": np.array((x, top+.12, z))}
    for name, at in phases.items():
        m.parts.append(cbin._lathe(f"{key}.insulator_{name}", at-(0, .10, 0), (0, 1, 0),
            [(0, 0), (0, .034), (.04, .034), (.05, .085), (.075, .085), (.085, .05), (.13, .05),
             (.14, .062), (.18, .03), (.18, 0)], "porcelain-insulator",
            role="pin-insulator", rated_kv=15., mass_kg=2.8))
        phases[name] = at+(0, .08, 0)
    neutral = np.array((x, arm_y-1.20, z))
    m.parts.append(cbin._box(f"{key}.neutral_rack", neutral, (.03, .06, .14), axes,
                             "galvanized-steel", role="secondary-rack"))
    m.parts.append(cbin._tube(f"{key}.ground", [(x+POLE_BUTT_R*across[0], top, z+POLE_BUTT_R*across[2]),
                              (x+POLE_BUTT_R*across[0], grade-.45, z+POLE_BUTT_R*across[2])],
                              .0033, "copper", role="pole-ground"))
    m.parts.append(cbin._lathe(f"{key}.ground_rod", (x+.6*across[0], grade-2.44, z+.6*across[2]),
                               (0, 1, 0), [(0, 0), (0, .0079), (2.44, .0079), (2.44, 0)], "copper",
                               role="ground-rod"))
    return {"pole": body.identity, "phases": phases, "neutral": neutral, "across": across,
            "line": line, "arm_y": arm_y, "top": top, "at": np.array((x, grade, z))}


def _span(m, key, a, b, phases=("A", "B", "C"), *, sag_frac=.018):
    """Bare 1/0 ACSR between two poles, hung on a shallow parabola."""
    names = []
    for name in (*phases, "N"):
        pa = a["neutral"] if name == "N" else a["phases"][name]
        pb = b["neutral"] if name == "N" else b["phases"][name]
        length = float(np.linalg.norm(pb-pa))
        sag = sag_frac*length
        pts = [pa+(pb-pa)*t-(0, 4*sag*t*(1-t), 0) for t in np.linspace(0, 1, 13)]
        part = cbin._tube(f"{key}.{name}", pts, ACSR_1_0_R, "aluminium", role="overhead-conductor",
                          conductor="1/0 ACSR", phase=name, span_m=length, sag_m=sag,
                          line_kv=PRIMARY_LINE_V/1e3 if name != "N" else 0.)
        m.parts.append(part)
        names.append(part.identity)
    return names


def _cutout(m, key, pole, phase, *, fuse_k):
    """A 15 kV porcelain fused cutout and a polymer arrester below the phase."""
    p = pole["phases"][phase]
    at = np.array((p[0], pole["arm_y"]-.32, p[2]))+pole["line"]*.16
    body = cbin._lathe(f"{key}.cutout", at-(0, .22, 0), (0, 1, 0),
                       [(0, 0), (0, .03), (.44, .03), (.44, 0)], "porcelain-insulator",
                       role="fused-cutout", rated_kv=15., fuse_link=f"{fuse_k}K", phase=phase)
    tube = cbin._lathe(f"{key}.fuse_tube", at-(0, .17, 0)+pole["line"]*.07, (0, 1, 0),
                       [(0, 0), (0, .016), (.34, .016), (.34, 0)], "black-nylon", role="fuse-holder")
    arrester = cbin._lathe(f"{key}.arrester", at-(0, .25, 0)-pole["line"]*.12, (0, 1, 0),
                           [(0, 0), (0, .03), (.03, .05), (.24, .05), (.27, .03), (.27, 0)],
                           "polypropylene-black", role="surge-arrester", mcov_kv=8.4)
    lead = cbin._tube(f"{key}.jumper", [p, at+(0, .24, 0)], .0047, "copper", role="cutout-jumper")
    m.parts.extend((body, tube, arrester, lead))
    return body


def _can(m, key, pole, phase, kva, serves):
    """A pole-type single-phase can, 7.2 kV to 120/240 V, below its cutout."""
    r, h = CAN[kva]
    cutout = _cutout(m, key, pole, phase, fuse_k=max(3, round(kva*1e3/PRIMARY_PHASE_V*1.5)))
    cutout_top = np.asarray(cutout.position)+(0, .44, 0)
    centre = pole["at"]*(1, 0, 1)+(0, pole["arm_y"]-2.10, 0)+pole["line"]*(POLE_TOP_R+r+.06)
    tank = cbin._lathe(f"{key}.tank", centre-(0, h/2, 0), (0, 1, 0),
                       [(0, 0), (0, r-.02), (.02, r), (h-.02, r), (h, r-.03), (h+.02, r-.03), (h+.02, 0)],
                       "galvanized-steel", role="pole-mount-transformer", mass_kg=180.+3.2*kva,
                       transformer={"kva": kva, "phases": 1, "primary_v": PRIMARY_PHASE_V,
                                    "secondary": "120/240", "secondary_v": 240., "form": "overhead",
                                    "impedance_pct": 2.0, "serves": serves})
    bushing = cbin._lathe(f"{key}.h1", centre+(0, h/2+.02, 0), (0, 1, 0),
                          [(0, 0), (0, .03), (.04, .04), (.10, .04), (.14, .025), (.14, 0)],
                          "porcelain-insulator", role="primary-bushing")
    hanger = cbin._box(f"{key}.hanger", centre-pole["line"]*(r+.03), (.10, h/2-.05, .025),
                       (pole["across"], (0, 1, 0), pole["line"]), "galvanized-steel", role="transformer-hanger")
    lead = cbin._tube(f"{key}.primary_lead", [cutout_top-(0, .44, 0), centre+(0, h/2+.16, 0)], .0047,
                      "copper", role="primary-lead")
    m.parts.extend((tank, bushing, hanger, lead))
    x_side = centre+pole["across"]*(r+.02)
    _port(tank, "x", "secondary-ac", x_side, tuple(pole["across"]), .02, role="secondary")
    return tank, x_side


def _riser(m, key, pole, grade, phases=("A", "B", "C")):
    """Cable terminations on an arm bracket, the cable down a U-guard and conduit."""
    base = pole["at"]-pole["line"]*(POLE_BUTT_R+.05)
    term_y = pole["arm_y"]-.62
    bracket = cbin._box(f"{key}.bracket", base*(1, 0, 1)+(0, term_y-.08, 0), (.55, .03, .05),
                        (pole["across"], (0, 1, 0), pole["line"]), "galvanized-steel", role="riser-bracket")
    m.parts.append(bracket)
    for i, name in enumerate(phases):
        at = base*(1, 0, 1)+(0, term_y, 0)+pole["across"]*(i-1)*.42
        m.parts.append(cbin._lathe(f"{key}.termination_{name}", at, (0, 1, 0),
            [(0, 0), (0, .03), (.05, .055), (.09, .03), (.13, .05), (.17, .03), (.21, .045), (.30, .02), (.30, 0)],
            "porcelain-insulator", role="cable-termination", rated_kv=15., phase=name))
        m.parts.append(cbin._tube(f"{key}.lead_{name}", [pole["phases"][name], at+(0, .30, 0)], .0047,
                                  "copper", role="riser-jumper"))
    m.parts.append(cbin._box(f"{key}.u_guard", base*(1, 0, 1)+(0, grade+1.5, 0), (.07, 1.5, .045),
                             (pole["across"], (0, 1, 0), pole["line"]), "galvanized-steel", role="u-guard"))
    m.parts.append(cbin._tube(f"{key}.cable", [base*(1, 0, 1)+(0, term_y, 0), base*(1, 0, 1)+(0, grade-MV_DEPTH, 0)],
                              MV_CABLE_R*1.8, "black-nylon", role="riser-cable", phases=list(phases)))
    return base*(1, 0, 1)+(0, grade-MV_DEPTH, 0)


def _mv_run(m, key, waypoints, phases, *, kv=PRIMARY_LINE_V/1e3):
    """15 kV cable in 3 in conduit 0.9 m deep, one conduit per circuit."""
    pipes, path = pipe_route(f"{m.identity}.{key}.conduit", waypoints, bore_m=MV_CONDUIT_BORE, wall_m=.0055,
                             bend_radius_m=.91, finish="power", circuit=key)
    m.parts.extend(pipes)
    m.parts.append(cbin._tube(f"{key}.cable", path, MV_CABLE_R*1.8, "black-nylon", role="mv-cable",
                              insulation="EPR 133 %", conductor="1/0 Al", rated_kv=15., line_kv=kv,
                              phases=list(phases), length_m=float(sum(np.linalg.norm(np.diff(path, axis=0), axis=1)))))
    return float(sum(np.linalg.norm(np.diff(path, axis=0), axis=1)))


def _padmount(m, key, at, grade, phases, kva, *, secondary, secondary_v, serves, facing=(0, 0, 1)):
    """A pad-mount transformer, dead-front, loop feed, on a precast pad."""
    half = PADMOUNT[(phases, kva)]
    facing = np.asarray(facing, float)
    side = np.array((facing[2], 0., -facing[0]))
    axes = (side, (0, 1, 0), facing)
    m.parts.append(cbin._box(f"{key}.pad", np.asarray(at)+(0, grade+.05, 0), (half[0]+.15, .05, half[2]+.15),
                             axes, "concrete", role="transformer-pad", mass_kg=900.))
    body = cbin._box(f"{key}.body", np.asarray(at)+(0, grade+.10+half[1], 0), half, axes, "cable-band-green",
                     role="pad-mount-transformer", mass_kg=600.+2.4*kva,
                     transformer={"kva": kva, "phases": phases, "form": "pad-mount",
                                  "primary_v": PRIMARY_LINE_V if phases == 3 else PRIMARY_PHASE_V,
                                  "secondary": secondary, "secondary_v": secondary_v, "loop_feed": True,
                                  "impedance_pct": 5.75 if phases == 3 else 2.0, "serves": serves})
    m.parts.append(body)
    front = np.asarray(at)+(0, grade+.10+half[1], 0)+facing*(half[2]+.002)
    for i in range(2*phases):
        m.parts.append(cbin._lathe(f"{key}.elbow_{i}", front-side*(half[0]*.55-.14*i)+(0, .12, 0), tuple(facing),
                                   [(0, 0), (0, .035), (.16, .03), (.16, 0)], "black-nylon",
                                   role="load-break-elbow", rated_a=200., rated_kv=15.))
    hv = np.asarray(at)-side*half[0]*.55+(0, grade-MV_DEPTH, 0)
    lv = np.asarray(at)+side*half[0]*.55+(0, grade-.61, 0)
    return body, hv, lv


def _vault(m, key, at, grade, *, half=(.61, .61, .61), parked=(), splice=None):
    """A precast concrete ground box, lid flush with grade."""
    at = np.asarray(at, float)
    inner = np.asarray(half)-.075
    centre = at+(0, grade-half[1], 0)
    axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    for name, offset, h in (("floor", (0, -half[1]+.0375, 0), (half[0], .0375, half[2])),
                            ("wall_n", (0, 0, -half[2]+.0375), (half[0], half[1], .0375)),
                            ("wall_s", (0, 0, half[2]-.0375), (half[0], half[1], .0375)),
                            ("wall_w", (-half[0]+.0375, 0, 0), (.0375, half[1], inner[2])),
                            ("wall_e", (half[0]-.0375, 0, 0), (.0375, half[1], inner[2]))):
        m.parts.append(cbin._box(f"{key}.{name}", centre+offset, h, axes, "concrete", role="vault-shell"))
    lid = cbin._box(f"{key}.lid", at+(0, grade-.025, 0), (half[0], .025, half[2]), axes, "cast-iron",
                    role="vault-lid", ground_box=True, legend="ELECTRIC 15 kV")
    m.parts.append(lid)
    for i, name in enumerate(parked):
        m.parts.append(cbin._lathe(f"{key}.cap_{name}", centre+(-.25+.25*i, 0, -inner[2]+.05), (0, 0, 1),
                                   [(0, 0), (0, .035), (.16, .03), (.18, .02), (.18, 0)], "cable-band-yellow",
                                   role="insulated-parking-cap", rated_kv=15., phase=name, terminated=True))
    if splice:
        m.parts.append(cbin._box(f"{key}.junction", centre, (.30, .08, .06), axes, "galvanized-steel",
                                 role="load-break-junction", ways=splice))
    return lid


def _metering_and_protection(m, pole, grade):
    """At the service pole: the utility's gang air-break switch, primary metering,
    then our three-phase recloser and its relay control."""
    x, _, z = pole["at"]
    across, line = pole["across"], pole["line"]
    axes = (across, (0, 1, 0), line)
    top = pole["top"]
    switch = cbin._box("service-switch.body", (x, top-.10, z)+line*.25, (.75, .05, .05), axes, "galvanized-steel",
                       role="gang-air-break-switch", owner="utility", rated_kv=15., rated_a=600.,
                       service_point=True)
    m.parts.append(switch)
    m.parts.append(cbin._tube("service-switch.operating_rod",
                              [(x, top-.10, z)+line*.25, (x, grade+1.10, z)+line*.25], .019,
                              "galvanized-steel", role="switch-operating-pipe"))
    m.parts.append(cbin._box("service-switch.handle", (x, grade+1.10, z)+line*.40, (.04, .02, .15), axes,
                             "galvanized-steel", role="switch-handle", lockable=True, owner="utility"))
    frame_y = pole["arm_y"]-1.55
    m.parts.append(cbin._box("primary-metering.frame", (x, frame_y, z)-line*.40, (.70, .04, .05), axes,
                             "galvanized-steel", role="metering-cluster-frame", owner="utility"))
    units = []
    for i, name in enumerate("ABC"):
        unit = cbin._lathe(f"primary-metering.unit_{name}", (x, frame_y+.04, z)-line*.40+across*(i-1)*.52,
                           (0, 1, 0), [(0, 0), (0, .13), (.36, .13), (.40, .05), (.56, .04), (.56, 0)],
                           "galvanized-steel", role="combination-ct-pt", owner="utility", phase=name,
                           ct_ratio="25:5", pt_ratio="60:1")
        units.append(unit)
    m.parts.extend(units)
    meter = cbin._lathe("primary-metering.meter", (x, grade+1.70, z)-line*(POLE_BUTT_R+.10), tuple(-line),
                        [(0, 0), (0, .09), (.16, .085), (.18, 0)], "galvanized-steel",
                        role="revenue-meter", owner="utility", form="9S", metering="primary",
                        replaces="house socket meter as the revenue point")
    m.parts.append(meter)
    m.parts.append(cbin._tube("primary-metering.secondary_conduit",
                              [(x, frame_y, z)-line*.40, (x, grade+1.88, z)-line*(POLE_BUTT_R+.05)],
                              .016, "galvanized-steel", role="metering-conduit"))
    recloser = cbin._box("recloser.body", (x, pole["arm_y"]-2.55, z)+line*.42, (.36, .30, .30), axes,
                         "white-enamel", role="three-phase-recloser", rated_kv=15.5, rated_a=630.,
                         interrupting_ka=12.5, medium="vacuum")
    control = cbin._box("recloser.control", (x, grade+1.45, z)+line*(POLE_BUTT_R+.20), (.27, .41, .16), axes,
                        "white-enamel", role="interconnection-relay",
                        protection=["50/51 overcurrent", "27/59 under/over voltage", "81O/U frequency",
                                    "32 reverse power", "25 sync check", "79 reclose blocked while islanded"],
                        network="rj45")
    m.parts.extend((recloser, control))
    m.parts.append(cbin._tube("recloser.control_cable",
                              [(x, pole["arm_y"]-2.85, z)+line*.42, (x, grade+1.86, z)+line*(POLE_BUTT_R+.20)],
                              .011, "black-nylon", role="control-cable"))
    return switch, units, meter, recloser, control


def backbone(document, grade):
    """Place the estate backbone on the house document's site.

    Returns the machine, its electrical edges (as name, a, b, medium, extra
    attributes), and the record the house keeps of it.
    """
    rooms = document["rooms"]
    m = _machine("estate-mv-backbone", "Estate 12.47 kV backbone",
                 "Medium-voltage service point, backbone poles, transformers and ground boxes.")
    # The city's own pole keeps its place; it now carries the primary to ours.
    city_at, p1_at, p2_at, p3_at = POLE_SITES.values()
    city = _pole(m, "city-pole", city_at, grade, p1_at, owner="utility")
    p1 = _pole(m, "pole-1", p1_at, grade, city_at)
    p2 = _pole(m, "pole-2", p2_at, grade, p1_at)
    p3 = _pole(m, "pole-3", p3_at, grade, p2_at)
    service = _span(m, "service-span", city, p1)
    # The electrical model (mv_backbone_model) reads each span's conductor positions on its poles.
    def span_record(key, a, b):
        return {"id": key, "from": a["pole"], "to": b["pole"],
                "conductors": {name: [a["phases"][name].tolist(), b["phases"][name].tolist()] for name in "ABC"}
                | {"N": [a["neutral"].tolist(), b["neutral"].tolist()]}}
    spans = [span_record("span-1-2", p1, p2), span_record("span-2-3", p2, p3)]
    cables = []
    switch, metering, meter, recloser, control = _metering_and_protection(m, p1, grade)
    backbone_spans = (_span(m, "span-1-2", p1, p2), _span(m, "span-2-3", p2, p3))
    barn, woodshop = rooms.get("barn"), rooms.get("woodshop")
    edges, transformers = [], []

    def node(identity):
        return identity if "/" in identity else "mv_backbone/"+identity

    def link(name, a, b, medium, **extra):
        edges.append((name, node(a), node(b), medium, extra))

    link("primary_service", "mv_backbone/city-pole.body", "mv_backbone/service-switch.body", "primary-ac",
         line_kv=PRIMARY_LINE_V/1e3, conductor="1/0 ACSR", owner="utility")
    link("primary_metering", "mv_backbone/service-switch.body", "mv_backbone/primary-metering.unit_B", "primary-ac")
    link("primary_recloser", "mv_backbone/primary-metering.unit_B", "mv_backbone/recloser.body", "primary-ac")
    link("primary_relay", "mv_backbone/recloser.control", "mv_backbone/recloser.body", "relay-trip")
    link("backbone_1_2", "mv_backbone/recloser.body", "mv_backbone/pole-2.body", "primary-ac",
         line_kv=PRIMARY_LINE_V/1e3, conductor="1/0 ACSR")
    link("backbone_2_3", "mv_backbone/pole-2.body", "mv_backbone/pole-3.body", "primary-ac",
         line_kv=PRIMARY_LINE_V/1e3, conductor="1/0 ACSR")

    # The house: phase A to a single-phase pad-mount beside the west courtyard,
    # underground from a riser on pole 1 past the recloser.
    house_at = (-4.0, 2.2)
    riser = _riser(m, "pole-1.riser", p1, grade, phases=("A",))
    pad, hv, lv = _padmount(m, "house-padmount", (house_at[0], 0, house_at[1]), grade, 1, 50,
                            secondary="120/240", secondary_v=240., serves="house", facing=(1, 0, 0))
    run = _mv_run(m, "house-primary", [riser, hv, hv*(1, 0, 1)+(0, grade+.10, 0)], ("A",))
    link("house_primary", "mv_backbone/pole-1.body", pad.identity, "primary-ac", phase="A", length_m=run)
    cables.append({"id": "house-primary", "from": "pole-1", "to": "house-padmount", "phases": ["A"], "length_m": run})
    transformers.append({"id": "house-padmount", "part": "mv_backbone/house-padmount.body", "form": "pad-mount",
                         "kva": 50, "phases": 1, "phase": "A", "serves": "house", "at": "house-padmount",
                         "secondary_v": 240., "impedance_pct": 2.0})
    # The lateral leaves the pad, enters the generator room's west wall, runs
    # along its ceiling and rises through the slab into the meter base.
    meter_base = (2.18, grade+1.16, 1.66)
    lateral = [lv*(1, 0, 1)+(0, grade+.10, 0), lv, (-1.95, grade-.61, meter_base[2]),
               (meter_base[0], grade-.61, meter_base[2]), meter_base]
    pipes, path = pipe_route(f"{m.identity}.house-lateral.conduit", lateral, bore_m=.0779, wall_m=.0055,
                             bend_radius_m=.46, finish="power", circuit="house-lateral")
    m.parts.extend(pipes)
    m.parts.append(cbin._tube("house-lateral.cable", path, .021, "black-nylon", role="service-lateral",
                              conductor="4/0-4/0-2/0 Al URD triplex", secondary="120/240"))

    # Barn and woodshop: cans on poles 2 and 3, B and C phases, secondaries
    # down the pole and underground to each building's own panel.
    outdoor = {}
    for key, pole, phase in (("barn", p2, "B"), ("woodshop", p3, "C")):
        if not rooms.get(key):
            continue
        tank, x_side = _can(m, f"{key}-can", pole, phase, 25, key)
        transformers.append({"id": f"{key}-can", "part": f"mv_backbone/{key}-can.tank", "form": "overhead",
                             "kva": 25, "phases": 1, "phase": phase, "serves": key,
                             "at": "pole-2" if pole is p2 else "pole-3", "secondary_v": 240., "impedance_pct": 2.0})
        link(f"{key}_tap", pole["pole"], f"mv_backbone/{key}-can.cutout", "primary-ac", phase=phase)
        link(f"{key}_can", f"mv_backbone/{key}-can.cutout", tank.identity, "primary-ac", phase=phase)
        outdoor[key] = {"transformer": node(tank.identity), "secondary_from": x_side.tolist()}
    # Garage plant: pole 3 riser, three-phase underground to the step-up
    # pad-mount behind the garage; its loop-through continues to the capped
    # three-phase stub for the grotto chip lab.
    garage = rooms.get("garage")
    if garage:
        g_at = (garage["at_m"][0]+7.4, -5.9)   # east of the freight elevator's apron and the plant stair's vault
        riser3 = _riser(m, "pole-3.riser", p3, grade)
        step_up, hv3, lv3 = _padmount(m, "plant-padmount", (g_at[0], 0, g_at[1]), grade, 3, 500,
                                      secondary="480Y/277", secondary_v=480., serves="garage plant",
                                      facing=(0, 0, -1))
        run = _mv_run(m, "plant-primary", [riser3, hv3, hv3*(1, 0, 1)+(0, grade+.10, 0)], ("A", "B", "C"))
        link("plant_primary", "mv_backbone/pole-3.body", step_up.identity, "primary-ac", length_m=run)
        cables.append({"id": "plant-primary", "from": "pole-3", "to": "plant-padmount", "phases": ["A", "B", "C"],
                       "length_m": run})
        transformers.append({"id": "plant-padmount", "part": "mv_backbone/plant-padmount.body", "form": "pad-mount",
                             "kva": 500, "phases": 3, "serves": "garage plant", "step_up": True,
                             "at": "plant-padmount", "secondary_v": 480., "impedance_pct": 5.75})
        # The plant's 480 V side waits capped at the garage's back wall.
        stub = [lv3*(1, 0, 1)+(0, grade+.10, 0), lv3, (lv3[0], lv3[1], -3.70)]
        pipes, _ = pipe_route(f"{m.identity}.plant-lv-stub.conduit", stub, bore_m=.1023, wall_m=.006,
                              bend_radius_m=.61, finish="power", circuit="plant-lv-stub")
        m.parts.extend(pipes)
        m.parts.append(cbin._lathe("plant-lv-stub.cap", (lv3[0], lv3[1], -3.70), (0, 0, 1),
                                   [(0, 0), (0, .058), (.04, .058), (.04, 0)], "pvc-pipe-grey",
                                   role="conduit-cap", terminated=True, pending="plant room"))
        lab_vault = (garage["at_m"][0]+garage["size_m"][0]+6.2, -4.6)
        lid = _vault(m, "chip-lab-vault", (lab_vault[0], 0, lab_vault[1]), grade, parked=("A", "B", "C"))
        vault_entry = (lab_vault[0], grade-MV_DEPTH, lab_vault[1]-.53)
        # loop-through: a second set of elbows leaves the same pad window
        loop = hv3+(-.28, 0, 0)
        run = _mv_run(m, "chip-lab-primary", [loop*(1, 0, 1)+(0, grade+.10, 0), loop, vault_entry], ("A", "B", "C"))
        link("chip_lab_primary", step_up.identity, lid.identity, "primary-ac", length_m=run, capped=True)
        cables.append({"id": "chip-lab-primary", "from": "plant-padmount", "to": None, "phases": ["A", "B", "C"],
                       "length_m": run, "capped": True})
    record = {"schema": "estate-mv-backbone-v1", "line_kv": PRIMARY_LINE_V/1e3, "phases": 3, "hz": 60.,
              "service_point": {"switch": "mv_backbone/service-switch.body", "meter": "mv_backbone/primary-metering.meter",
                                "recloser": "mv_backbone/recloser.body", "relay": "mv_backbone/recloser.control"},
              "poles": [{"id": key, "part": f"mv_backbone/{key}.body"} for key in ("city-pole", "pole-1", "pole-2", "pole-3")],
              "transformers": transformers, "outbuildings": outdoor, "spans": spans, "cables": cables,
              "chip_lab_stub": "mv_backbone/chip-lab-vault.lid" if garage else None}
    return m, edges, record
