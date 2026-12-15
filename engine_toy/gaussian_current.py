"""Gaussian pickup board shared by the house meters and portable meter."""
from dataclasses import asdict

import pcb
import sympy as sp
from crt_law_kit import s

# The fixed pickup is centred. The hand probe's offset is measured across
# the selected conductor, in units of the sensor's spatial standard deviation.
INPUTS = ("sense_v", "active_a", "quadrature_a", "offset_sigma", "line_a", "return_a")
OUTPUTS = ("detected_a", "detected_w", "detected_v", "inductive_var", "resistive_ohm",
           "imbalance_a", "ground_trip")
SIGNAL = pcb.Signal("f64", 1, 1, 60., "RMS meter sample")


def detector():
    pins = tuple(pcb.Pin(key, flow, SIGNAL) for flow, keys in (("in", INPUTS), ("out", OUTPUTS))
                 for key in keys)
    chip = pcb.Chip("pickup", "sympy", pins, source="gaussian_current.law")
    return pcb.Machine("gaussian-current-detector", [pcb.Board("sensor", [chip])],
                       [pcb.Connector(pin.name, "pickup."+pin.name, kind="card-edge") for pin in pins])


def law():
    v, i, q, x, line, neutral = map(s, INPUTS)
    gain = sp.exp(-x*x/2)
    delta = sp.Abs(line-neutral)
    # Parallel equivalent R. An open circuit has no finite resistance.
    values = (gain*sp.sqrt(i*i+q*q), v*i*gain, v, v*q*gain,
              sp.Piecewise((v/sp.Max(i*gain, 1.e-12), i*gain>0), (-1, True)),
              delta, sp.Piecewise((1, delta>=.005), (0, True)))
    return tuple(sp.Eq(s(key), value, evaluate=False) for key, value in zip(OUTPUTS, values, strict=True))


def multimeter():
    from light_table_parts import _machine, _port
    from room_parts import _box
    import connector_bin as cbin
    machine = _machine("field-meter", "Digital multimeter", "Portable Gaussian current detector.")
    shell = _box("field-meter.shell",(-.042,0,-.022),(.042,.157,.022),"cable-band-yellow",
                 portable_label=machine.label, interaction_tool="multimeter",
                 catalogue_item="measure.multimeter")
    _port(shell,"rest","machine-support",(0,0,0),(0,-1,0),.02,mating=False,role="portable-rest")
    machine.parts.extend((shell,
        _box("field-meter.pcb",(-.035,.009,-.016),(.035,.15,-.014),"fr4-laminate",
             role="circuit-board",pcb_machine=asdict(detector())),
        _box("field-meter.lens",(-.035,.107,.022),(.035,.144,.026),"black-nylon"),
        cbin._lathe("field-meter.selector",(0,.064,.022),(0,0,1),
                    [(0,0),(0,.023),(.011,.023),(.011,0)],"black-nylon")))
    for sign,finish in ((-1,"black-nylon"),(1,"cable-band-red")):
        machine.parts.append(cbin._lathe(f"field-meter.input_{sign}",(.019*sign,.018,.022),(0,0,1),
                             [(0,.004),(0,.008),(.005,.008),(.005,.004)],finish))
    return machine
