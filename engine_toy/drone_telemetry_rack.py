"""Mechanical packaging parts for the folded telemetry head."""
from dataclasses import replace

import numpy as np

from connector_bin import _box, _lathe
from light_table_parts import _contact, _machine, _port
from drone_thruster_pack import _motor
from optical_bench_parts import _slide
from scatter_cluster import X, Y, Z


CANISTER_SETBACK_M = .024
FOLD_INLET_M = -.078
CARTRIDGE_DATUM_M = -.084
FOCUS_TRAVEL_M = .012


def _ring(name, left, right, inner, outer, material, role):
    profile = [(left,inner),(left,outer),(right,outer),(right,inner),(left,inner)]
    return _lathe(name,(0.,0.,0.),Z,profile,material,role=role,segments=96)


def _drive(m, name, stator, rotor, station, terminal_radius):
    motor = _motor(name)
    stator.actuator = replace(motor,gear_ratio=1.,gear_efficiency=1.)
    stator.attributes["drives_joint"] = rotor.identity
    rotor.attributes["joint"] = dict(type="continuous",axis=list(Z),limit_deg=[0.,360.],
                                     continuous_rotation=True,action=name)
    for sign, terminal in ((1.,"drive-plus"),(-1.,"drive-return")):
        _port(stator,terminal,"electrical-contact",
              station*Z+terminal_radius*X+sign*.0015*Y,X,.0008,mating=False,role=terminal)
    bearing = _contact(name+".bearing",stator.identity,rotor.identity)
    bearing.constraint = "revolute"
    bearing.attributes.update(axis=list(Z),continuous_rotation=True)
    m.lines.append(bearing)


def source_roll():
    """Drive the top cartridge around the stationary inlet and coolant jacket."""
    m = _machine("telemetry-source-roll","Canister roll drive","Fixed wet jacket, dry rotor")
    # The motor and its two race seats surround the neck. Keep the bore open.
    z = FOLD_INLET_M-CANISTER_SETBACK_M-.0015
    fixed = _ring("canister.stator",z-.012,z,.023,.027,"black_anodize","servo-motor")
    turning = _ring("canister.rotor",z-.012,z,.019,.022,"aluminium","source-roll-rotor")
    m.parts.extend((fixed,turning))
    _drive(m,"source-roll",fixed,turning,z-.006,.027)
    for label,left in (("upper",z-.011),("lower",z-.003)):
        race = _ring("canister.race."+label,left,left+.002,.022,.023,"stainless-steel","roll-bearing")
        m.parts.append(race)
        m.lines.append(_contact(race.identity+".seat",fixed.identity,race.identity))
    return m


def cap_spindle(cap_station):
    """Upper concentric support with room for the stationary supply sleeve."""
    m = _machine("telemetry-cap-spindle","Open-bore cap bearing","Upper source shaft support")
    seat = _ring("cap.bearing",cap_station,cap_station+.004,.0034,.0075,
                 "stainless-steel","roll-bearing")
    spindle = _ring("cap.spindle",cap_station,cap_station+.007,.0034,.0053,
                    "aluminium","source-roll-spindle")
    bearing = _contact("cap.spindle-bearing",seat.identity,spindle.identity)
    bearing.constraint = "revolute"
    bearing.attributes.update(axis=list(Z),continuous_rotation=True)
    m.parts.extend((seat,spindle))
    m.lines.append(bearing)
    return m


def front_roll():
    """Peripheral drive supporting the original independently indexed cassette."""
    m = _machine("telemetry-front-roll","Front element roll drive","Open centre")
    fixed = _ring("front.stator",-.006,0.,.0225,.025,"black_anodize","servo-motor")
    turning = _ring("front.rotor",-.006,0.,.0209,.02125,"aluminium","front-roll-rotor")
    race = _ring("front.race",-.005,-.002,.02125,.0225,"stainless-steel","roll-bearing")
    m.parts.extend((fixed,turning,race))
    _drive(m,"front-roll",fixed,turning,-.003,.025)
    m.lines.append(_contact(race.identity+".seat",fixed.identity,race.identity))
    return m


def sampler_neck():
    """Open, removable cartridge seat between the canister and fold inlet."""
    m = _machine("telemetry-sampler-neck", "Sampler and collector cartridge seat", "")
    start = FOLD_INLET_M-CANISTER_SETBACK_M-.0015
    end = FOLD_INLET_M
    ring = _lathe("neck.receiver",(0.,0.,0.),Z,
                  [(start,.0186),(start,.023),(end-.004,.023),
                   (end,.020),(end,.014),(end-.004,.0186),(start,.0186)],
                  "aluminium",role="sampler-neck",segments=80)
    _port(ring,"canister","structural-mount",start*Z,-Z,.023,role="canister-coupling")
    _port(ring,"fold","structural-mount",end*Z,Z,.020,role="neck-fold-coupling")
    ring.attributes.update(removable_cartridge=True, insertion_axis=list(Z))
    m.parts.append(ring)
    return m


def focus_rack(length, focus_at):
    """Miniature Light Table rail and native slider behind the mirror box."""
    if not .026 <= length <= .1 or not .008 <= focus_at <= length-.008:
        raise ValueError("Focus carriage needs clearance at both rail ends")
    m = _machine("telemetry-focus-rack", "Light Table focus rack", "")
    eye = np.eye(3)
    rail = _box("rack.rail", (0.,-.010,length/2), (.006,.001,length/2), eye,
                "aluminium",role="rail-guide")
    _port(rail,"rail_seat","structural-mount",(0.,-.009,focus_at),Y,.004,
          joint="single-axis-slider",joint_axis=Z,role="rail-seat")
    half_travel = min(FOCUS_TRAVEL_M/2, focus_at-.008, length-focus_at-.008)
    shoe = _box("rack.carriage",(0.,-.007,focus_at),(.004,.002,.004),eye,
                "brass",role="rail-carriage")
    shoe.attributes["joint"] = _slide(Z,-half_travel,half_travel,"focus_rack_slide")
    _port(shoe,"deck","structural-mount",(0.,-.005,focus_at),Y,.004,role="deck")
    yoke = _lathe("rack.carriage.lens-yoke",(0.,0.,focus_at),Z,
                  [(-.001,.0032),(-.001,.005),(.001,.005),(.001,.0032),(-.001,.0032)],
                  "aluminium",role="rack-lens-yoke",segments=64)
    m.parts.extend((rail,shoe,yoke))
    guide = _contact("rack.guide",rail.identity,shoe.identity)
    guide.constraint = "prismatic"
    guide.attributes.update(axis=list(Z),limit_m=[-half_travel,half_travel])
    m.lines.extend((guide,_contact("rack.yoke",shoe.identity,yoke.identity)))
    return m


def head_coupling(length):
    """Bored two-piece joint directly behind the mirror box."""
    if not .006 <= length <= .038:
        raise ValueError("Mirror box coupling needs a separate seating face")
    m = _machine("telemetry-head-coupling","Mirror box coupling","Removable roll joint")
    shoulder = length*.55
    def ring(name,left,right,inside,outside,material):
        return _lathe(name,(0.,0.,0.),Z,
                      [(left,inside),(left,outside),(right,outside),(right,inside),(left,inside)],
                      material,role="mirror-box-coupling",segments=80)
    body = ring("coupling.body",0.,shoulder,.014,.020,"aluminium")
    collar = ring("coupling.collar",shoulder,length,.014,.022,"black_anodize")
    _port(collar,"box","structural-mount",length*Z,Z,.020,role="mirror-box-seat")
    sleeve = ring("coupling.stator",shoulder,length,.0225,.026,"black_anodize")
    sleeve.part_role = "servo-motor"
    for i, left in enumerate((shoulder, length-(length-shoulder)/4)):
        race = ring(f"coupling.race-{i}",left,left+(length-shoulder)/4,
                    .022,.0225,"stainless-steel")
        race.part_role = "roll-bearing"
        m.parts.append(race)
        m.lines.append(_contact(race.identity+".seat",sleeve.identity,race.identity))
    m.parts.extend((body,collar,sleeve))
    m.lines.append(_contact("coupling.stator-seat",body.identity,sleeve.identity))
    _drive(m,"head_coupling_roll",sleeve,collar,(shoulder+length)/2,.026)
    return m
