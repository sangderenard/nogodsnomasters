"""The emitter: the high-voltage supply, the gun's triode and its focus
(einzel lens, astigmatism quadrupole, waists). One beam, leaving the gun on
the tube's axis.

Reads the drive's `blank` (or a TV board's grid) and the Z-axis input
(`z_axis`, volts at the panel's Z-AXIS jack: positive blanks, as on a lab
scope, through the Z amplifier's `z_axis_gain` onto the grid); writes the beam's
current, energy and momentum and its focus for the deflector, the envelope
and the screen. Moved from crt_scope_law (2026-12-09); see crt_law_kit.
"""
import sympy as sp

from crt_law_kit import LawSystem, c, e, eps0, kB, mc2, me, s

LAW = LawSystem()
let = LAW.let
blank = s("blank")


# ---- supply and gun: the grounded outer coating and the anode inner coating are the filter capacitor
Va = s("anode_voltage")
grid = s("grid_voltage") - blank*s("blanking_voltage") - s("z_axis_gain")*s("z_axis")
I = let("beam_current", s("gun_perveance")*sp.Max(grid + Va/s("amplification_factor"), 0)**sp.Rational(3, 2))
C_tube = eps0*s("glass_permittivity")*s("coating_area")/s("glass_thickness")
Vinf = s("supply_voltage") - I*s("supply_resistance")
let("anode_voltage_next", Vinf + (Va - Vinf)*sp.exp(-s("dt")/(s("supply_resistance")*C_tube)))

gamma = let("gamma", 1 + e*Va/mc2)
p0 = let("p0", sp.sqrt((mc2 + e*Va)**2 - mc2**2)/c)
Etot = let("total_energy", mc2 + e*Va)


# ---- focus (einzel weak lens), astigmatism quadrupole, waists: the front-panel pots
def rel(Vv): return Vv*(1 + e*Vv/(2*mc2))
a_ = let("lens_mean", (rel(Va) + rel(s("focus_voltage")))/2)
b_ = let("lens_half", (rel(s("focus_voltage")) - rel(Va))/2)
x_ = b_/a_
integral = sp.Piecewise((4/a_**2*(sp.Rational(1, 3) + x_**2/5 + x_**4/7 + x_**6/9), sp.Abs(x_) < sp.Float("0.05")),
                        ((2*a_*sp.log((a_ + b_)/(a_ - b_)) - 4*b_)/b_**3, True))
P = let("lens_power", 2*sp.Rational(3, 16)*b_**2*(sp.Float("1.318")/s("lens_radius"))*integral)
pv = (gamma**2 - 1)*mc2/gamma
q = let("quad_power", 2*e*s("astigmatism_voltage")*s("quad_length")/(s("quad_radius")**2*pv))
fx = let("focus_x", 1/(P - q - 1/s("crossover_distance")))
fy = let("focus_y", 1/(P + q - 1/s("crossover_distance")))
ax = let("alpha_x", s("aperture_radius")/sp.Abs(fx))
ay = let("alpha_y", s("aperture_radius")/sp.Abs(fy))
beta = sp.sqrt(1 - 1/gamma**2)
thermal = let("thermal_emittance", s("crossover_radius")*sp.sqrt(kB*s("cathode_temperature")/(e*Va)))
K = let("perveance", 2*I/((4*sp.pi*eps0*me*c**3/e)*beta**3*gamma**3))
wx = let("waist_x", sp.sqrt((thermal/ax)**2 + (s("aperture_radius")*sp.exp(-ax**2/(2*K)))**2))
wy = let("waist_y", sp.sqrt((thermal/ay)**2 + (s("aperture_radius")*sp.exp(-ay**2/(2*K)))**2))

STAGES = (
    ("crt_supply", ["beam_current", "anode_voltage_next", "gamma", "p0", "total_energy"]),
    ("crt_optics", ["focus_x", "focus_y", "alpha_x", "alpha_y", "waist_x", "waist_y"]),
)


def stage_laws():
    return LAW.stage_laws(STAGES)
