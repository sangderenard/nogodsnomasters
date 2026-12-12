"""A studio flash power pack's law: a capacitor bank, its charger, and a xenon tube's discharge.

The pack (a conventional capacitor-discharge pack, as studio "power packs" are built):

  POWER (stops below full, 0 .. -STOPS)  whole stops switch capacitors out of the bank (each halves C); the
                       fraction of a stop trims the charge voltage, never above the rated V_FULL: so energy
                       E = 1/2 C V^2 halves a stop, and the flash grows shorter as power falls, as real packs do.
  charger              a current-limited supply (CHARGE_A) fills the bank toward its set voltage; above it (power
                       turned down) a dump resistor bleeds the bank down; READY lights within READY of the set.
  trigger              the sync input: a rising edge while ready fires the tube (the trigger transformer ionises it).
  tube                 a xenon flash tube on the Goncz law V = K0 sqrt(I), in series with the bank's wiring
                       inductance L and resistance R. Each step solves the semi-implicit circuit
                           L (i' - i) / dt = v - R i' - K0 sqrt(i')
                       exactly: a quadratic in x = sqrt(i') with one positive root, so it holds at any step, even
                       as the current falls to nothing; then v' = v - i' dt / C.
  extinction           the arc goes out when the bank falls below V_EXTINCT (the tube can no longer hold it).
  light                the tube's electrical power K0 x i' times its efficiency: radiant watts out of the head.

State carried step to step: v (bank volts), i (tube amps), firing (0/1), trigger_last (the sync line's last
level), energy (joules into the tube this flash). The step dt is the table's managed substep: microseconds while
the tube burns, the exposure integrating the light over it.
"""
import sympy as sp

from crt_law_kit import LawSystem, s

#: the pack's rating: watt-seconds at full power, its full charge voltage, the most stops it turns down
E_FULL, V_FULL, STOPS = 1200.0, 400.0, 6
#: the charger's current limit (A), the dump resistor (ohm), READY within this fraction of the set voltage
CHARGE_A, DUMP_OHM, READY = 2.5, 100.0, 0.97
#: the tube (Goncz K0 for a ~100 mm arc, 7 mm bore, 450 torr xenon), the bank's wiring L and R, extinction volts
K0, WIRING_H, WIRING_OHM, V_EXTINCT = 18.0, 30e-6, 0.05, 60.0
#: radiant watts out per electrical watt into the tube (xenon, broadband)
EFFICIENCY = 0.5

C_FULL = 2 * E_FULL / V_FULL ** 2


def bank(power_stops):
    """(capacitance F, set voltage V) for POWER at `power_stops` (0 full, -STOPS least): whole stops switch
    capacitors, the fraction trims the voltage down (never up)."""
    p = sp.Min(sp.Max(power_stops, -STOPS), 0)
    whole = sp.ceiling(p)                     # -0.5 -> 0: the full bank, its voltage trimmed half a stop
    return C_FULL * 2 ** whole, V_FULL * 2 ** ((p - whole) / 2)


def stage_laws():
    law = LawSystem()
    dt, v, i = s("dt"), s("v"), s("i")
    c, v_set = bank(s("power_stops"))
    law.let("capacitance", c)
    law.let("v_set", v_set)
    ready = sp.Piecewise((1, v >= READY * v_set), (0, True))
    law.let("ready", ready)
    # fire on the sync line's rising edge while ready; burn until extinction
    rising = sp.Piecewise((1, (s("trigger") > sp.Rational(1, 2)) & (s("trigger_last") < sp.Rational(1, 2))),
                          (0, True))
    lit = sp.Min(1, s("firing") + rising * ready)
    law.let("trigger_last_next", sp.Piecewise((1, s("trigger") > sp.Rational(1, 2)), (0, True)))  # latched
    a = WIRING_H / dt + WIRING_OHM
    b = WIRING_H * i / dt + v
    x = (-K0 + sp.sqrt(K0 ** 2 + 4 * a * b)) / (2 * a)
    i_burn = lit * x ** 2
    law.let("i_next", i_burn)
    tube_w = lit * K0 * x * x ** 2
    law.let("tube_power", tube_w)
    law.let("light", EFFICIENCY * tube_w)
    v_after = v - i_burn * dt / c
    burning = sp.Piecewise((lit, v_after > V_EXTINCT), (0, True))
    law.let("firing_next", burning)
    law.let("energy_next", s("energy") * sp.Min(1, s("firing") + (1 - rising)) + tube_w * dt)
    # the charger works only while the tube is dark; above the set voltage the dump resistor bleeds the bank down
    charge = sp.Min(CHARGE_A * dt / c, sp.Max(v_set - v_after, 0))
    dump = sp.Min((v_after - v_set) * dt / (DUMP_OHM * c), sp.Max(v_after - v_set, 0))
    law.let("v_next", v_after + (1 - burning) * (charge - dump))
    return law.stage_laws((("pack", ["capacitance", "v_set", "ready", "trigger_last_next", "i_next", "tube_power",
                                     "light", "firing_next", "energy_next", "v_next"]),))


PARAMS = {"power_stops": 0.0, "trigger": 0.0, "trigger_last": 0.0, "v": 0.0, "i": 0.0, "firing": 0.0,
          "energy": 0.0, "dt": 5e-6}
