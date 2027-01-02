"""Mechanical packaging parts for the folded telemetry head."""
import numpy as np

from connector_bin import _box, _lathe
from light_table_parts import _contact, _machine, _port
from optical_bench_parts import _slide, _turn
from scatter_cluster import Y, Z


CANISTER_SETBACK_M = .024
FOLD_INLET_M = -.078
CARTRIDGE_DATUM_M = -.084
FOCUS_TRAVEL_M = .012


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
    collar.attributes["joint"] = _turn(Z,-180.,180.,"head_coupling_roll")
    _port(collar,"box","structural-mount",length*Z,Z,.020,role="mirror-box-seat")
    bearing = _contact("coupling.bearing",body.identity,collar.identity)
    bearing.constraint = "revolute"
    bearing.attributes.update(axis=list(Z),pivot_m=[0.,0.,shoulder])
    m.parts.extend((body,collar))
    m.lines.append(bearing)
    return m
