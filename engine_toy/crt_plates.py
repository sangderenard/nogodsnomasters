"""Deflector, electrostatic: the Y then X plate pairs. Exact relativistic
passage of a uniform field, Maxwell edge map for the fringe.

Reads the drive's `y_deflection_voltage`/`x_deflection_voltage` and the
emitter's `p0`/`total_energy`; the beam enters on the axis (one beam). Writes
the deflected beam state every deflector writes: `deflected_{x,y,z}` and
`deflected_p{x,y,z}`. Moved from crt_scope_law (2026-12-09); see crt_law_kit.
"""
import sympy as sp

from crt_law_kit import LawSystem, c, cosh_minus_one_over, e, mc2, s, sinh_over

LAW = LawSystem()
let = LAW.let
vy, vx = s("y_deflection_voltage"), s("x_deflection_voltage")
p0, Etot = s("p0"), s("total_energy")


# ---- plates: exact relativistic passage of a uniform field; Maxwell edge map for the fringe
def fringe(gap):
    cc = 2*sp.pi*s("neck_radius")/gap - 1          # u + exp(u) = cc, one Newton step from log(cc)
    return gap/(2*sp.pi)*(1 + sp.log(cc) - sp.log(cc)/(1 + cc))


dyf = let("y_fringe", fringe(s("y_plate_gap")))
Ly = let("y_effective_length", s("y_plate_length") + 2*dyf)
sy = let("y_rapidity", e*vy*Ly/(s("y_plate_gap")*c*p0))
py = let("py_plates", Etot/c*sy*sinh_over(sy))
y1 = let("y_after_y_plates", Etot*Ly/(c*p0)*cosh_minus_one_over(sy))
pz1 = let("pz_after_y_plates", sp.sqrt(p0**2 - py**2))
dxf = let("x_fringe", fringe(s("x_plate_gap")))
Lx = let("x_effective_length", s("x_plate_length") + 2*dxf)
z_x_in = s("x_plate_z") - dxf
y2 = let("y_at_x_plates", y1 + py/pz1*(z_x_in - (s("y_plate_z") + s("y_plate_length") + dyf)))
Eperp = sp.sqrt(mc2**2 + c**2*(py**2 + pz1**2))
sx = let("x_rapidity", e*vx*Lx/(s("x_plate_gap")*c*pz1))
px = let("px_plates", Eperp/c*sx*sinh_over(sx))
x3 = let("x_after_x_plates", Eperp*Lx/(c*pz1)*cosh_minus_one_over(sx))
y3 = let("y_after_x_plates", y2 + py/pz1*Lx)
z3 = let("z_after_x_plates", z_x_in + Lx)
pz3 = let("pz_after_x_plates", sp.sqrt(p0**2 - px**2 - py**2))
# the deflected beam state (every deflector publishes it under these names)
LAW.vec("deflected", *zip("xyz", (x3, y3, z3)))
LAW.vec("deflected_p", *zip("xyz", (px, py, pz3)))

STAGES = (
    ("crt_y_plates", ["py_plates", "y_at_x_plates", "pz_after_y_plates"]),
    ("crt_x_plates", ["deflected_x", "deflected_y", "deflected_z",
                      "deflected_p_x", "deflected_p_y", "deflected_p_z"]),
)


def stage_laws():
    return LAW.stage_laws(STAGES)
