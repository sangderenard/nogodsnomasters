"""The light table's laser drive: the stage programmer's circuit as one nodal law.

The same circuit `light_table_scene.programmed_drive_circuit` builds for the
settled DC solve, stated as a circuit board (circuit_law), as the rack's power
strip is (power_strip_law): the bench supply's EMF behind its output
resistance (a Norton source) feeds the programmer's bus through the bench
lead's copper; each laser channel's current regulator, its DC equivalent
resistance, drives a module (its load, `module_ohm`) through that channel's
lead. All channels share the feed, so one solve carries their common drop.

Each channel's requested fraction of nominal optical gain is its programmer
setting `laser_<k>_fraction`, times the remote convenience pot's divided
sense voltage when one is plugged into the channel (`pot_<k>_fitted`). The
pot's network (reference, track and return copper, the wiper's copper into
the programmer's sense input) is a series-parallel ladder; its sense
voltage is written here in its exact closed form, the same network
`programmed_drive_circuit` solves for it.

The supply holds its current limit (`current_limit`, the channel's CURRENT
knob): the network is linear and resistive, so when the constant-voltage
solve would draw more, the supply's regulator lowers its EMF until it
draws the limit, and every node voltage and branch current scales by the
same factor (limit / constant-voltage current). The supply's readouts are
reported as `supply_volts_out` (at its posts), `supply_amps_out`, and its
CV and CC lamps `supply_cv`, `supply_cc`.

A channel with no lead plugged in (`laser_<k>_fitted` = 0) has its regulator
open: its module nodes stay defined through the lead's copper and carry no
current. The decoupling capacitors carry nothing at DC and are left out, as
the settled solve leaves them out.

The cables' copper is written into the parameters when the table is composed
(`light_table_scene.wire_drive`), from the routed Machine cables' conductor
records.
"""
import sympy as sp

from circuit_law import nodal_law, phi
from crt_law_kit import s
from light_table_parts import kit

#: the programmer's laser channels
CHANNELS = 4

PARAMS = dict(supply_v=kit("cps_supply_v"), output_enabled=1.0, source_ohm=0.01, current_limit=1e6,
              feed_positive_ohm=0.01, feed_return_ohm=0.01,
              module_ohm=kit("cps_supply_v") / kit("cps_supply_current_a"),
              operating_a=kit("cps_supply_current_a"), threshold_fraction=kit("cps_threshold_fraction"),
              pot_sense_ohm=1e6,
              **{f"laser_{k}_{c}": v for k in range(CHANNELS)
                 for c, v in (("fitted", 0.0), ("fraction", 1.0), ("positive_ohm", 0.01), ("return_ohm", 0.01))},
              **{f"pot_{k}_{c}": v for k in range(CHANNELS)
                 for c, v in (("fitted", 0.0), ("setting", 1.0), ("total_ohm", 10_000.0), ("reference_ohm", 0.01),
                              ("wiper_ohm", 0.01), ("return_ohm", 0.01))})


def pot_sense(k):
    """The remote pot's sense voltage per volt at its reference: the reference
    copper and upper track in series with (lower track and return copper) in
    parallel with (wiper copper and the programmer's sense input)."""
    total, setting = s(f"pot_{k}_total_ohm"), s(f"pot_{k}_setting")
    upper = sp.Max(1e-6, total * (1 - setting))
    lower = sp.Max(1e-6, total * setting)
    down = lower + s(f"pot_{k}_return_ohm")
    sense_path = s(f"pot_{k}_wiper_ohm") + s("pot_sense_ohm")
    wiper = down * sense_path / (down + sense_path)
    return wiper / (s(f"pot_{k}_reference_ohm") + upper + wiper) * s("pot_sense_ohm") / sense_path


def circuit():
    """(branches, sources, reference, outputs) for circuit_law.nodal_law."""
    supply, source = s("supply_v"), s("source_ohm")
    branches = [("supply_source", "jack_pos", "gnd", 1 / source),
                ("bench_positive", "jack_pos", "bus_pos", 1 / s("feed_positive_ohm")),
                ("bench_return", "bus_neg", "gnd", 1 / s("feed_return_ohm"))]
    drawn = (supply * s("output_enabled") - phi("jack_pos")) / source
    # constant current: the whole linear network scaled by the factor that holds the limit
    scale = sp.Min(1, s("current_limit") / sp.Max(drawn, 1e-12))
    outputs = {"supply_a": scale * drawn, "supply_amps_out": scale * drawn,
               "supply_volts_out": scale * phi("jack_pos"),
               "supply_cc": sp.Piecewise((1, scale < 1), (0, True)),
               "supply_cv": s("output_enabled") * sp.Piecewise((0, scale < 1), (1, True))}
    for k in range(CHANNELS):
        fitted = s(f"pot_{k}_fitted")
        fraction = sp.Min(1, sp.Max(0, s(f"laser_{k}_fraction") * (fitted * pot_sense(k) + 1 - fitted)))
        target = s("operating_a") * (s("threshold_fraction") + fraction * (1 - s("threshold_fraction")))
        series = (source + s("feed_positive_ohm") + s("feed_return_ohm") + s(f"laser_{k}_positive_ohm")
                  + s(f"laser_{k}_return_ohm") + s("module_ohm"))
        # the regulator's DC equivalent: the resistance that draws the target
        # current from the nominal supply; open at zero (finite leakage)
        regulator = sp.Piecewise((1e9, sp.Le(fraction, 0)), (sp.Max(0.01, supply / target - series), True))
        output, pos, neg = f"output_{k}", f"module_pos_{k}", f"module_neg_{k}"
        branches += [(f"controller_{k}", "bus_pos", output, s(f"laser_{k}_fitted") / regulator),
                     (f"laser_positive_{k}", output, pos, 1 / s(f"laser_{k}_positive_ohm")),
                     (f"module_load_{k}", neg, pos, 1 / s("module_ohm")),
                     (f"laser_return_{k}", neg, "bus_neg", 1 / s(f"laser_{k}_return_ohm"))]
        current = scale * (phi(pos) - phi(neg)) / s("module_ohm")
        outputs[f"laser_{k}_current_a"] = current
        # optical power over nominal: zero below the lasing threshold, linear to the operating current
        outputs[f"laser_{k}_gain"] = sp.Max(0, (current - s("threshold_fraction") * s("operating_a"))
                                            / ((1 - s("threshold_fraction")) * s("operating_a")))
    return branches, [("jack_pos", supply * s("output_enabled") / source)], "gnd", outputs


def stage_laws():
    return {"drive": nodal_law(*circuit())}
