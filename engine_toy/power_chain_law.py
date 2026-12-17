"""The building's power chain as one law on the power canvas: utility, generator and battery inverter through a
transfer switch to the panel that feeds the rack's strip, and the charger keeping the bank up.

Sources (each an EMF behind a source resistance, at 120 V nominal):
  utility    UTILITY_V (0 in an outage) behind UTILITY_OHM
  generator  a permanent-magnet generator's EMF, GEN_KE volts per rpm at GEN_RPM while GEN_RUN, behind GEN_OHM
  inverter   the bank through a sine inverter regulated to INVERTER_V while the bank is above its cut-off (an
             under-volt disconnect at BANK_CUTOFF_V), behind INVERTER_OHM; it draws its output power over its
             efficiency from the bank
Transfer switch: utility when it is good (above 105 V); else the generator once it has been good (above 108 V)
for GEN_DWELL_S (the switch's dwell, so a generator still spinning up is not loaded); else the inverter.
SOURCE (0 utility, 1 generator, 2 inverter) and the generator's good-for timer GEN_OK_T are the state.

The panel: the load is the strip's draw, LOAD_W at the panel's nominal 120 V, an admittance Y = LOAD_W / 120^2;
the panel's volts are the source's EMF divided across its resistance and the load, PANEL_V = E / (1 + R Y) (the
strip's own wall feed is its WALL_V: wire PANEL_V to it). LOAD_A the current.

The bank: its open-circuit volts and resistance come from the battery cells' row (battery_cells.cell_row: every
cell of the bank in the batch), and BANK_A goes back to it (+ discharging). On utility or generator the charger
charges it: constant current CHARGE_A until the bank's terminal volts reach CV_V, then held at CV_V (the current
tapers); its draw on the source is the charge power over CHARGE_EFF.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

#: the canvas these laws run on: the building's power, its own canvas at its own speed
CANVAS = "power"
NOMINAL_V = 120.0

LAW = LawSystem()
dt = s("dt")
utility_ok = s("utility_v") > 105
# Generator start, as a real install wires it. The transfer switch's start contact closes while the utility is
# out (after its start delay); the inverter/charger's auto-generator-start (AGS) relay latches closed when the bank
# falls to ags_start_v and opens again once charging brings it up to ags_stop_v. The switch's pair lands on the
# inverter's AGS input, paralleled with its own relay there, and one two-wire start cable runs on to the
# generator: gen_start is the OR of the two. The generator's switch: 0 OFF, 1 RUN, 2 AUTO (runs while
# gen_start is closed).
LAW.let("utility_out_t_next", sp.Piecewise((0, utility_ok), (s("utility_out_t") + dt, True)))
ats_start = s("utility_out_t") >= s("ats_start_delay_s")
LAW.let("ags_latch_next", sp.Piecewise((1, s("bank_ocv") <= s("ags_start_v")), (0, s("bank_ocv") >= s("ags_stop_v")),
                                       (s("ags_latch"), True)))
LAW.let("ats_start", sp.Piecewise((1, ats_start), (0, True)))
LAW.let("gen_start", sp.Piecewise((1, ats_start | (s("ags_latch") > 0.5)), (0, True)))
gen_running = sp.Piecewise((1, sp.Eq(s("gen_mode"), 1)),
                           (1, sp.Eq(s("gen_mode"), 2) & (ats_start | (s("ags_latch") > 0.5))), (0, True))
LAW.let("gen_run", gen_running)
# the generator's volts are its head's, from Engine Sim on the panel's card (generator_engine_chip.py): the
# terminal volts its windings hold at the speed the engine really turns, under the demand sent it below
gen_emf = s("gen_v") * gen_running
gen_ok = gen_emf > 108
LAW.let("gen_ok_t_next", sp.Piecewise((s("gen_ok_t") + dt, gen_ok), (0, True)))
bank_ok = s("bank_ocv") > s("bank_cutoff_v")
LAW.let("source_next", sp.Piecewise((0, utility_ok), (1, gen_ok & (s("gen_ok_t") >= s("gen_dwell_s"))),
                                    (2, bank_ok & (s("inverter_on") > 0.5)), (3, True)))
src = s("source")
emf = sp.Piecewise((s("utility_v"), sp.Eq(src, 0)), (gen_emf, sp.Eq(src, 1)),
                   (sp.Piecewise((s("inverter_v"), bank_ok), (0, True)), sp.Eq(src, 2)), (0, True))
r_src = sp.Piecewise((s("utility_ohm"), sp.Eq(src, 0)), (0, sp.Eq(src, 1)),
                     (s("inverter_ohm"), True))
y_load = s("load_w") / NOMINAL_V ** 2
panel_v = emf / (1 + r_src * y_load)
LAW.let("panel_v", panel_v)
LAW.let("load_a", panel_v * y_load)
p_out = panel_v * panel_v * y_load
# the charger, on utility or generator: CC until the terminal volts reach CV, then tapering at CV
on_mains = sp.Eq(src, 0) | sp.Eq(src, 1)
taper = sp.Max(0, (s("cv_v") - s("bank_ocv")) / sp.Max(s("bank_r"), sp.Rational(1, 100000)))
discharge_a = sp.Piecewise((p_out / (s("inverter_eff") * sp.Max(s("bank_ocv"), 1)), sp.Eq(src, 2)), (0, True))
acceptance_a = sp.Min(taper,sp.Max(s("bank_charge_limit_a"),0))
solar_a = sp.Min(sp.Max(s("pv_available_a"), 0), acceptance_a + discharge_a)
charge_a = sp.Piecewise((sp.Min(s("charge_a"), sp.Max(0, acceptance_a - solar_a)), on_mains), (0, True))
net_a = discharge_a - solar_a - charge_a
LAW.let("pv_charge_a", solar_a)
LAW.let("bank_a", net_a)
LAW.let("bank_v", s("bank_ocv") - net_a * s("bank_r"))
LAW.let("source_w", p_out + sp.Piecewise((s("bank_ocv") * charge_a / s("charge_eff"), on_mains), (0, True)))
LAW.let("gen_load", sp.Piecewise((p_out / s("gen_rated_w"), sp.Eq(src, 1)), (0, True)))
for k, name in enumerate(("utility", "generator", "inverter")):
    LAW.let(f"{name}_lamp", sp.Piecewise((1, sp.Eq(src, k)), (0, True)))

# the utility's kWh meter: the energy drawn from the utility while it is the source (its register, kept in kWh)
LAW.let("utility_kwh_next", s("utility_kwh") + sp.Piecewise((s("source_w") * dt / 3.6e6, sp.Eq(src, 0)), (0, True)))
# what the house asks the generator for, in watts at rated volts: its loads and the charger while it is the
# source. Engine Sim's head turns that into the crank's load; nothing here computes a torque.
LAW.let("gen_demand_w", sp.Piecewise((s("load_w") + s("bank_ocv") * charge_a / s("charge_eff"), sp.Eq(src, 1)),
                                     (0, True)))

STAGES = (("start", ["utility_out_t_next", "ags_latch_next", "ats_start", "gen_start", "gen_run"]),
          ("transfer", ["gen_ok_t_next", "source_next"]),
          ("supply", ["panel_v", "load_a", "pv_charge_a", "bank_a", "bank_v", "source_w", "gen_load", "gen_demand_w",
                      "utility_lamp", "generator_lamp", "inverter_lamp"]),
          ("meter", ["utility_kwh_next"]))

PARAMS = dict(utility_v=120.0, utility_ohm=0.25, gen_mode=2.0, utility_out_t=0.0, ats_start_delay_s=3.0,
              ags_latch=0.0, ags_start_v=48.0, ags_stop_v=54.4, ats_start=0.0, gen_start=0.0, gen_run=0.0, gen_rpm=0.0, gen_v=0.0,
              gen_rated_w=5500.0, gen_dwell_s=10.0, gen_ok_t=0.0, inverter_on=1.0, inverter_v=120.0,
              inverter_ohm=0.05, inverter_eff=0.92, bank_ocv=51.2, bank_r=0.02, bank_cutoff_v=42.0,
              charge_a=20.0, cv_v=56.4, charge_eff=0.90, load_w=300.0, source=0.0,
              pv_available_a=0.0, pv_charge_a=0.0, bank_charge_limit_a=50.0,
              panel_v=120.0, load_a=0.0, bank_a=0.0, bank_v=51.2, source_w=0.0, gen_load=0.0,
              utility_lamp=1.0, generator_lamp=0.0, inverter_lamp=0.0,
              utility_kwh=0.0, gen_demand_w=0.0)


def stage_laws():
    return LAW.stage_laws(STAGES)
