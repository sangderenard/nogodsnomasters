"""Deflector, magnetic: a cos-theta saddle pair (uniform field mu0*N*I/(4a)),
ferrite image factor, rigid placement; the exact helix through it.

Reads its drive board's `h_current`/`v_current` and the emitter's `p0`; the
beam enters on the axis from the gun (one beam). Writes the deflected beam
state every deflector writes: `deflected_{x,y,z}` and `deflected_p{x,y,z}`.
The law has no zero-field branch (it divides by |B|): its drive must hold a
current. Moved from crt_scope_law (2026-12-09); see crt_law_kit.
"""
import sympy as sp

from crt_law_kit import LawSystem, cross, dot, e, mu0, norm, s, xyz

LAW = LawSystem()
let, vec = LAW.let, LAW.vec
# the beam as the gun launches it: on the axis at the cathode, along +z
r3 = [0, 0, 0]
p3 = [0, 0, s("p0")]

ferrite = 1 + (s("ferrite_mu") - 1)/(s("ferrite_mu") + 1)*s("yoke_radius")**2/s("ferrite_radius")**2
Bh = mu0*s("h_turns")*s("h_current")/(4*s("yoke_radius"))*ferrite
Bv = mu0*s("v_turns")*s("v_current")/(4*s("yoke_radius"))*ferrite
pit, yaw, rol = s("yoke_pitch"), s("yoke_yaw"), s("yoke_roll")
Rx = sp.Matrix([[1, 0, 0], [0, sp.cos(pit), -sp.sin(pit)], [0, sp.sin(pit), sp.cos(pit)]])
Ry = sp.Matrix([[sp.cos(yaw), 0, sp.sin(yaw)], [0, 1, 0], [-sp.sin(yaw), 0, sp.cos(yaw)]])
Rz = sp.Matrix([[sp.cos(rol), -sp.sin(rol), 0], [sp.sin(rol), sp.cos(rol), 0], [0, 0, 1]])
Rot = Rz*Ry*Rx
B = vec("yoke_field", *zip("xyz", list(Rot*sp.Matrix([-Bv, Bh, 0]))))
n = vec("yoke_axis", *zip("xyz", list(Rot*sp.Matrix([0, 0, 1]))))
centre = [s("yoke_dx"), s("yoke_dy"), s("yoke_z") + s("yoke_length")/2 + s("yoke_dz")]
pmag = let("p_magnitude", norm(p3))
dirn = [pi/pmag for pi in p3]
s_in = let("yoke_entry_path", (-s("yoke_length")/2 - dot(n, [r3[i] - centre[i] for i in range(3)]))/dot(n, dirn))
r4 = vec("yoke_entry", *zip("xyz", [r3[i] + dirn[i]*s_in for i in range(3)]))
Bmag = let("yoke_field_magnitude", norm(B))
bh = [Bi/Bmag for Bi in B]
p_par = let("p_along_field", dot(p3, bh))
pperp = vec("p_across_field", *zip("xyz", [p3[i] - p_par*bh[i] for i in range(3)]))
pperp_mag = let("p_across_magnitude", norm(pperp))
u = [pi/pperp_mag for pi in pperp]
w = vec("yoke_turn_direction", *zip("xyz", cross(bh, u)))   # dp/dt = e|B| b x v for an electron
R = let("yoke_radius_of_curvature", pperp_mag/(e*Bmag))
a1 = let("axis_along_u", dot(n, u))
a2 = let("axis_along_w", dot(n, w))
Sx, Cx = sp.symbols("Sx Cx", real=True)
k = s("yoke_length")/R
roots = sp.solve([a1*Sx + a2*(1 - Cx) - k, Sx**2 + Cx**2 - 1], [Sx, Cx], dict=True)
sample = {a1: sp.Float("0.999"), a2: sp.Float("0.01"), R: sp.Float("1.0"), s("yoke_length"): sp.Float("0.05")}
root = min(roots, key=lambda r: abs(complex(sp.N((1 - r[Cx]).subs(sample)))))
S_exit = let("yoke_sin_turn", root[Sx])
C_exit = let("yoke_cos_turn", root[Cx])
# sin(phi/2), its own column (stage crt_yoke_solve) so the series below is in
# powers of one value: inlined, every half**n became its own (2(1+C))**(-n/2).
half = let("yoke_half_turn", S_exit/sp.sqrt(2*(1 + C_exit)))
# asin series to the ninth power, in Horner form: the same polynomial, one
# square of half and four multiply-adds instead of four separate powers.
h2 = half**2
phi = let("yoke_turn_angle", 2*half*(1 + h2*(sp.Rational(1, 6) + h2*(sp.Rational(3, 40)
                                     + h2*(sp.Rational(15, 336) + h2*sp.Rational(105, 3456))))))
r5 = vec("deflected", *zip("xyz", [r4[i] + R*(u[i]*S_exit + w[i]*(1 - C_exit)) + bh[i]*p_par/pperp_mag*R*phi
                                   for i in range(3)]))
p5 = vec("deflected_p", *zip("xyz", [pperp_mag*(u[i]*C_exit + w[i]*S_exit) + p_par*bh[i] for i in range(3)]))

STAGES = (
    ("crt_yoke_field", xyz("yoke_field") + xyz("yoke_axis")),
    ("crt_yoke_entry", xyz("yoke_entry") + ["yoke_field_magnitude", "p_along_field"]
                       + xyz("p_across_field") + ["p_across_magnitude"]),
    ("crt_yoke_turn", xyz("yoke_turn_direction") + ["yoke_radius_of_curvature", "axis_along_u",
                                                   "axis_along_w"]),
    ("crt_yoke_solve", ["yoke_sin_turn", "yoke_cos_turn", "yoke_half_turn"]),
    ("crt_yoke_angle", ["yoke_turn_angle"]),
    ("crt_yoke_exit", xyz("deflected") + xyz("deflected_p")),
)


def stage_laws():
    return LAW.stage_laws(STAGES)
