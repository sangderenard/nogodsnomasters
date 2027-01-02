"""Equipment, electrical interfaces and proposed card allocation for the serviceable drone.

Each item is a function or an individual device. A channel, a cable and the
part it controls have separate records. Only the pickup inspection can say
whether a particular set of cards has been built.
"""
from collections import Counter
from functools import lru_cache

import avatar_drone
import board_from_pcb
from drone_avionics import REGULATORS, RIBBON_SIGNALS, expanded_socket, thrusters
from drone_carousel import BAYS, QUADRANTS, Bay
from drone_electrical import PACK, RESERVED_CONTACTS, SHUNT_OHMS, socket_device
from drone_manifolds import (COIL_H, COIL_OHMS, METER_INDUCTANCE_H, METER_MOTOR,
                             OUTLETS, SOURCES, isolation_manifold, metering_bank)
from drone_thruster_pack import pack


from drone_scan import HEADS as CAMERAS
LEGS = ("front", "rear_left", "rear_right")
# One matched pair of occupied seats at each station. The remaining
# positions are available for conversion, conditioning and expansion.
STATIONS = (1, 4, 8, 11, 15, 18, 22)
SERVICE_BAY = 24


def location(bay):
    return f"{bay.deck[0].upper()}{bay.number:02d}.{bay.seat}"


def stations():
    """Upper and lower cards share the same number and seat."""
    for number in STATIONS:
        for seat in (1, 2):
            yield Bay("logic", number, seat), Bay("power", number, seat)


def manifest():
    """The order list, indexed by the actual bay a pickup must fit."""
    cards = {}
    for upper, lower in stations():
        cards[upper] = f"loop{upper.seat}"
        cards[lower] = f"motor{lower.seat}"
    cards[Bay("logic", SERVICE_BAY, 1)] = "cpu_dock"
    cards[Bay("power", SERVICE_BAY, 1)] = "coils"
    return cards


@lru_cache(maxsize=1)
def _equipment():
    flight = avatar_drone.drone()
    nozzles = {p.attributes["thruster_id"]: p.identity.split(".", 1)[1]
               for p in flight.parts if "thruster_id" in p.attributes}
    meters = [p.identity for p in metering_bank().parts if p.part_role == "servo-motor"]
    source = isolation_manifold()
    coils = [p.identity for p in source.parts if p.part_role == "solenoid-coil"]
    diodes = [p.identity for p in source.parts if p.part_role == "flyback-diode"]
    motors = {p.actuator.identity: p for p in pack().parts if p.part_role == "servo-motor"}
    if tuple(nozzles) != thrusters() or len(meters) != len(nozzles) or len(meters) != OUTLETS:
        raise ValueError("The nozzle, socket and metering channel orders disagree")
    if len(coils) != SOURCES or len(diodes) != SOURCES:
        raise ValueError("Check the source cartridge and clamp count")
    return nozzles, meters, coils, diodes, motors


def inventory():
    """Return serializable equipment and pin schedules. No simulation or flight law."""
    nozzles, meters, coils, diodes, motors = _equipment()
    chip = expanded_socket()
    side, pins = board_from_pcb.cpu_contacts(chip, RESERVED_CONTACTS)
    old_side, old = board_from_pcb.cpu_contacts(socket_device(), RESERVED_CONTACTS)
    if any(pins[k] != v for k, v in old.items()):
        raise ValueError("Original socket contact moved")
    devices, axes, leads, owners = [], [], [], {}

    def add(tag, group, item, state, note, *, pin="", rail="", course="", bench="", interface=""):
        if pin:
            if pin not in pins or pin in owners:
                raise ValueError(f"{tag}: missing or multiply allocated signal {pin}")
            owners[pin] = tag
        devices.append(dict(id=tag, system=group, device=item, status=state, rail=rail,
                            signal=pin, pad=pins.get(pin, ""), interface=interface,
                            course_part=course, bench_part=bench, evidence=note))

    slots = tuple(stations())

    def axis(tag, command, feedback=""):
        bank, channel = divmod(len(axes), 3)
        upper, lower = slots[bank]
        axes.append(dict(axis=tag, command=command, feedback=feedback or "local only, unresolved",
                         logic=location(upper), control=f"J1.{3*channel+1}–{3*channel+3}",
                         power=location(lower), bridge=f"JCMD.{2*channel+1}–{2*channel+2}",
                         output=f"JLOAD.{2*channel+1}–{2*channel+2}", channel=channel+1))

    def harness(name, fields):
        leads.extend(dict(harness=name, pin=i, function=field or "open") for i, field in enumerate(fields, 1))

    for i, (name, nozzle) in enumerate(nozzles.items(), 1):
        tag, header = f"T{i:02d}", f"JTH{i}"
        harness(f"{header} / {name}", RIBBON_SIGNALS)
        add(tag, name, "Thrust outlet", "Course", "One nozzle. Its metering motor lives on the central manifold.",
            course=nozzle, interface=header)
        for j, (kind, command, sense) in enumerate((("throttle", "throttle", "throttle_position"),
                                                    ("pitch", "vector_x", "pitch_angle"),
                                                    ("yaw", "vector_z", "yaw_angle"))):
            cmd, measured = f"{name}_{command}", f"{name}_{sense}"
            key = f"{tag}.{kind}"
            axis(key, cmd, measured)
            if j == 0:
                ref, resistance, inductance = meters[i-1], METER_MOTOR.r_ohm, METER_INDUCTANCE_H
                description = "Butterfly drive"
                note = f"Meter bank M{i} pins {2*i-1}/{2*i}. Route these leads to the bank."
            else:
                motor = motors[f"{kind}-motor"]
                ref, resistance, inductance = motor.identity, motor.actuator.winding_ohm, motor.actuator.inductance_h
                description = f"{kind.title()} gearmotor"
                note = "One two-axis pack exists on the bench. Ten installations are planned."
            add(key, name, description, "Bench" if not j else "Prototype",
                f"{note} Winding {resistance:g} ohm, {inductance*1000:g} mH.",
                pin=cmd, rail="6 V proposed", bench=ref, interface=f"{header}.{2*j+1}/{2*j+2}")
            add(f"{tag}.{sense}", name, f"{kind.title()} position", "Pin only",
                "Feedback transducer and conditioning absent.", pin=measured, interface=f"{header}.{11+j}")
        for field, title, idx, note in (
            ("flow", "Flow transducer", 9, "Course calculates consumption from valve demand."),
            ("load", "Load transducer", 10, "Course reports valve fraction times bus voltage. Measurand still open."),
            ("temperature", "Temperature probe", 14, "Additional socket contact. No course measurement.")):
            add(f"{tag}.{field}", name, title, "Pin only", note, pin=f"{name}_{field}", interface=f"{header}.{idx}")
        add(f"{tag}.ignition", name, "Ignition output", "Pin only",
            "Course asserts with flow. Fuel-dependent igniter, power stage and load unspecified.",
            pin=f"{name}_ignition", interface=f"{header}.7")
        add(f"{tag}.source", name, "Fuel selection request", "Signal",
            "Three shared sources feed one gallery. Simultaneous independent fuel choices are unavailable.",
            pin=f"{name}_fuel_source", interface=f"{header}.8")
        add(f"{tag}.health", name, "Health line", "Harness only",
            "No assigned instrument or processor contact.", interface=f"{header}.15")

    for i, (coil, diode) in enumerate(zip(coils, diodes, strict=True), 1):
        add(f"S{i}.coil", "Fuel", "Normally closed source solenoid", "Bench",
            f"{COIL_OHMS:g} ohm, {COIL_H*1000:g} mH. Selection logic unresolved.", rail="12 V",
            bench=coil, interface=f"P{SERVICE_BAY}.1 JLOAD.{2*i-1}/{2*i}")
        add(f"S{i}.clamp", "Fuel", "Flyback diode", "Bench", "Across source winding.", bench=diode)
        add(f"S{i}.level", "Fuel", "Tank level transducer", "Pin only",
            "60 mL course reservoir with calculated contents. No sender.", pin=f"tank_level_{i}",
            course=f"reserve_tank_{i}", interface=f"JTOOL.{i}")
    harness("Source Micro-Fit", [f"S{i}{end}" for i in range(1, SOURCES+1) for end in "+-"])
    harness("Meter Micro-Fit", [f"M{i}{end}" for i in range(1, OUTLETS+1) for end in "+-"])

    arms = [p.name for p in chip.pins if p.signal.meaning == "arm_servo"]
    for i, pin in enumerate(arms, 1):
        part = pin.removeprefix("servo_")
        tag = f"A{i}"
        axis(tag, pin)
        add(tag, "Graspers", part.removeprefix("grasper_").replace("_", " "), "Course motion",
            "Joint only. Motor load absent. The wrist follows the forearm.", course=part, pin=pin,
            interface=f"JARM.{i} proposed" if i <= 6 else "JARM short two signals")
        add(tag+".sense", "Graspers", "Joint angle pickup", "Open", "Local feedback path missing.")
    for i, leg in enumerate(LEGS, 1):
        pin, tag = f"landing_strut_{i}", f"L{i}"
        axis(tag, pin)
        add(tag, "Landing gear", leg.replace("_", " ")+" linear actuator", "Course motion",
            "115 mm travel. All three follow one command in the course. Drive load absent.",
            course=f"leg_{leg}_shaft", pin=pin, interface=f"JLEG.{i}")
        add(tag+".sense", "Landing gear", "Travel pickup", "Open", "Local feedback path missing.")
    axis("H1", "hose_motor")
    add("H1", "Sampler", "Collector hose motor", "Signal", "Course has fixed plumbing and a collect command.",
        pin="hose_motor", interface="JTOOL.4")
    add("H1.sense", "Sampler", "Hose feedback provision", "Open", "Feedback variable not selected.")
    add("H2", "Sampler", "Sample pump", "Course", "One pump body and 170 mL receiver. Drive sharing with H1 unresolved.",
        course="sampler_pump")
    add("H3", "Service", "Hatch actuation", "Course motion",
        "Powered hinge motion in course accounting. No assigned motor, controller or socket pin.", course="service_hatch")

    for i, name in enumerate(CAMERAS, 1):
        add(f"C{i}", "Imaging", name+" range head", "Bench", "Single-shot T1 depth. Course pin still reads zero.",
            pin=f"camera_feed_{i}", course="optic_lens" if i == 1 else f"camera_{name}_lens", interface=f"JCAM.{i}")
    for name in ("left", "right"):
        add("LED."+name, "Service", "Red indicator", "Course",
            "No ranging instrument or LED circuit found.", course="sensor_led_"+name)
    add("UNPLUG", "Service", "Momentary collar switch", "Course", "Avatar socket release control.",
        course="button_socket_press")
    add("LED.blue", "Service", "Blue button lamp", "Course", "Integrated into the release control. No separate load.",
        course="button_socket_press")
    add("UMB", "Service", "Avatar umbilical", "Course", "Eight contacts. Player card remains external.", course="socket_flange")
    harness("Avatar socket", [f"socket_contact_{i}" for i in range(1, 9)])
    harness("J_DOCK", ["GND","dock_connected","VCC",None])
    add("DOCK.lock","Cargo","Dock status switch","Prototype","Belly contact. Lockout not wired into flight.",
        pin="dock_connected",bench="dock_switch",interface="J_DOCK.2")
    add("DOCK.air","Cargo","Air coupling","Prototype","Pass-through to pod gallery.",bench="dock_air")
    from drone_cargo import fit_pods
    from scatter_cluster import cluster
    pod = fit_pods(avatar_drone.drone(hover_y=0.),1)
    for part in pod.parts:
        if ".pod1." not in part.identity:
            continue
        sub = part.identity.split(".pod1.")[1]
        if sub.startswith("pack.") or part.part_role in ("load-ring","dock-contact","cold-jet","air-reservoir",
                "pneumatic-coupling","cargo-contact","avatar-socket"):
            add("POD."+sub,"Per cargo pod",part.part_role or sub,"Prototype",
                "Mechanical and circuit inventory. No live storage or gas ledger.",bench=sub)
    head = cluster().build_graph()
    for node in head["nodes"]:
        if "emitter" in node or node.get("part_role") in ("optical-detector","circuit-board","lc-adapter"):
            tag = node["identity"]
            add("RX."+tag,"Optional scatter head",node["emitter"]["profile"] if "emitter" in node else node["part_role"],
                "Bench","One Dark Studio test head. No flight integration.",bench=tag,
                rail="5 V" if "emitter" in node else "unresolved")

    add("BAT", "Storage", f"{PACK.series}S{PACK.parallel}P lithium pack", "Course",
        f"{PACK.nominal_v:g} V nominal, {PACK.capacity_ah:g} Ah, {PACK.nominal_v*PACK.capacity_ah:g} Wh. "
        "Same cells laid flat on the bench. Course power accounting is aggregate.", course="power_pack")
    for i in range(PACK.cells):
        add(f"BAT.{i+1}", "Storage", PACK.cell, "Course", "Series cell, included in BAT.",
            course=f"lfp_cell_{i+1}", bench=f"pack.cell_{i}")
    add("BMS", "Storage", "Battery management board", "Prototype",
        "UPS tray geometry. Cell balancing and protection not demonstrated.", bench="UPS battery tray")
    add("CB", "Storage", "Pack breaker", "Course", "24 A marking. No tested trip curve.", course="battery_breaker")
    for terminal in ("plus", "return"):
        add(f"BAT.{terminal}", "Storage", "Battery terminal and lead", "Course",
            "Course routes directly to its original flight card.", course="battery_"+terminal, interface="J_PWR")
        add(f"DOCK.{terminal}", "Storage", "Front foot charging contact", "Course",
            "Dock link to battery terminal. 2 A course charge limit.", course="leg_front_charge_"+terminal)
    add("DOCK.charge", "Storage", "Charging electronics", "Open", "Course calculates charging. Charger location unresolved.")
    for role, model, net, voltage, amps, _ in REGULATORS:
        add("REG."+role, "Conversion", model, "Bench",
            f"{amps:g} A bench model. Fleet converter quantity, feeds and limits unresolved.",
            rail=f"{voltage:g} V", bench=f"{role}-regulator", interface=net)
    for signal, item, evidence in (
        ("voltage", "Bus voltage sense", "39k/10k divider on flat prototype."),
        ("current", "Bus current sense", f"{SHUNT_OHMS*1000:g} milliohm shunt on earlier motherboard."),
        ("battery_charge", "Charge estimate", "Course charge state. No physical gauge fitted.")):
        add("BAT."+signal, "Telemetry", item, "Signal" if signal=="battery_charge" else "Bench",
            evidence+" No ADC link to socket.", pin=signal)
    add("DOCK.current", "Telemetry", "Charger current", "Signal",
        "Course mains_current output only. No socket contact or separate instrument.")
    add("IMU", "Navigation", "Inertial sensing", "Open", "No inertial instrument feeding the processor.")
    for signal, item, meaning in (("raw", "Raw triplet", "target minus position"),
                                  ("integrated", "Integrated triplet", "accumulated position error")):
        add("NAV."+signal, "Navigation", item, "Signal", f"Course exports {meaning}. No inertial measurement.",
            pin=signal)
    add("CPU", "Avionics", "Autopilot processor", "Course", "Course processor only. Expanded socket is unprogrammed.",
        course="flight_card.processor", rail="VCC")
    add("CLOCK", "Avionics", "Clock input", "Pin only", "No fitted oscillator on the carrier.", pin="CLKIN")
    add("REF", "Avionics", "Logic reference", "Contact", "Socket common.", pin="GND")
    add("VCC", "Avionics", "Logic power", "Contact", "Socket supply.", pin="VCC", rail="5 V")
    for key, desc, note in (
        ("IO", "Chip to electrical interface", "Input conversion, output setpoints and references missing."),
        ("BRIDGE", "Drive request conversion", "42 analogue requests need paired bridge commands."),
        ("SELECT", "Shared fuel selection", "Ten requests need arbitration before the three coils."),
        ("IGN", "Ignition power stages", "Ten requests, load and switching hardware unresolved."),
        ("POWER", "Power distribution", "Pack feeds, per-rail protection, return bonds and current ratings unresolved.")):
        add(key, "Interfaces", desc, "Open", note)

    if set(owners) != set(pins) or len(axes) != 3 * len(slots):
        raise ValueError(f"Review card capacity and unallocated socket pins {set(pins)-set(owners)}")
    directions = {p.name:p.direction for p in chip.pins}
    by_number = {n:k for k,n in pins.items()}
    contacts = []
    for pad in range(1, side**2 + 1):
        signal = by_number.get(pad, "")
        contacts.append(dict(pad=pad, signal=signal, direction=directions.get(signal, ""),
                             owner=owners.get(signal, ""), status="original" if signal in old else
                             "expanded" if signal else "untraced"))
    positions = manifest()
    seats = [dict(seat=location(bay), card=positions.get(bay, "vacant"), slot=bay.slot,
                  quadrant=(bay.number-1)//(BAYS//QUADRANTS)+1)
             for deck in ("logic","power") for n in range(1,BAYS+1) for s in (1,2) for bay in [Bay(deck,n,s)]]
    return dict(devices=devices, axes=axes, contacts=contacts, harness=leads, seats=seats,
                summary=dict(axes=len(axes), coils=len(coils), outlets=len(nozzles), arms=len(arms),
                             camera_heads=len(CAMERAS), assigned=len(pins), spare=side**2-len(pins),
                             original=len(old), original_spare=old_side**2-len(old),
                             positions=len(seats), cards=len(positions), tiles=2*QUADRANTS,
                             status=dict(Counter(x["status"] for x in devices))))
