"""The dimmer pack, its tungsten fresnel and the speed-ring modifiers."""
import math

import sympy as sp

import dimmer_law
import hot_light_parts
import light_modifiers
import tungsten_head_law


_COMPILED = {}


def _step(laws, values):
    """Evaluate `laws` in order (a plain-float reference, not what runs)."""
    key = id(laws)
    if key not in _COMPILED:
        _COMPILED[key] = [(str(eq.lhs), sorted(map(str, eq.rhs.free_symbols)),
                           sp.lambdify(sorted(eq.rhs.free_symbols, key=str), eq.rhs, "math")) for eq in laws]
    out = {}
    for name, args, f in _COMPILED[key]:
        env = {**values, **out}
        out[name] = float(f(*[env[a] for a in args]))
    return out


def test_the_firing_angle_gives_exactly_the_curve():
    g = sp.Symbol("g")
    f = sp.lambdify(g, dimmer_law.firing_angle(g), "math")
    worst = max(abs(dimmer_law.reference_rms(f(k / 100)) - k / 100) for k in range(1, 100))
    assert worst < 1e-9


def test_a_dimmed_fresnel_settles_and_the_breaker_holds_it():
    ch = {**dimmer_law.params(1), "ch_1_level": 0.5, "ch_1_curve": 1.0}     # power curve: half the power
    lamp = dict(tungsten_head_law.PARAMS)
    pack = dimmer_law.stage_laws(1)["pack"]
    head = tungsten_head_law.stage_laws()
    head = head["lamp"] + head["beam"]
    for _ in range(500):                                          # 2 s at 4 ms
        lamp_r = (lamp["lamp_resistance_cold_ohm"] + (lamp["lamp_resistance_hot_ohm"] - lamp["lamp_resistance_cold_ohm"])
                  * min(1, max(0, (lamp["filament_temperature_k"] - 293.15) / (3200 - 293.15))))
        ch["ch_1_load_ohm"] = lamp_r
        o = _step(pack, ch)
        ch["ch_1_breaker_heat"], ch["ch_1_tripped"] = o["ch_1_breaker_heat_next"], o["ch_1_tripped_next"]
        lamp["lamp_voltage_v"] = o["ch_1_output_v"]
        h = _step(head, lamp)
        lamp["filament_temperature_k"] = h["filament_temperature_k_next"]
    assert abs(o["ch_1_output_v"] - 120 * math.sqrt(0.5)) < 0.05
    assert ch["ch_1_tripped"] == 0.0                                 # a cold filament's inrush does not trip it
    assert 0.2 < h["light_relative"] < 0.45                          # tungsten: lumens ~ V^3.4 (0.707^3.4 = 0.31)
    assert 2500 < h["colour_k"] < 3000                               # dimmed tungsten warms


def test_an_overload_trips_and_latches_until_reset():
    ch = {**dimmer_law.params(1), "ch_1_level": 1.0, "ch_1_load_ohm": 6.0}  # 20 A on a 10 A breaker
    pack = dimmer_law.stage_laws(1)["pack"]
    t = 0.0
    while ch["ch_1_tripped"] < 0.5 and t < 60:
        o = _step(pack, ch)
        ch["ch_1_breaker_heat"], ch["ch_1_tripped"] = o["ch_1_breaker_heat_next"], o["ch_1_tripped_next"]
        t += ch["dt"]
    assert 8.0 < t < 12.0                                            # twice rated: BREAKER_S / 3
    assert _step(pack, ch)["ch_1_output_v"] == 0.0


def test_the_machines_build_and_declare_what_studio_reads():
    for build in (*hot_light_parts.HOT_LIGHT_PARTS.values(), *light_modifiers.MODIFIER_PARTS.values()):
        build().build_graph()
    lens = next(p for p in hot_light_parts.fresnel().parts if p.part_role == "emitter")
    assert lens.attributes["emitter"]["column"] == "light_relative"
    box = light_modifiers.softbox()
    front = next(p for p in box.parts if p.part_role == "emitter")
    assert front.attributes["emitter"]["lambertian"] and front.attributes["emitter"]["grid_half_angle_deg"] == 45.0
