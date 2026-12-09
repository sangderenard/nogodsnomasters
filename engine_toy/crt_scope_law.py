"""One SymPy system of equations for an oscilloscope CRT, given as is to
native_package.pieces_from_equations (SymPy -> AbstractTensor -> native).

One row = one beam sample landing near one phosphor texel.  Every equation is
Eq(variable, expression); later equations use earlier variables.

Moved unchanged from E:/SpeakToMe/temp/crt-scope/launcher/crt_system.py (2026-12-03). The
parts that run each stage are declared in oscilloscope_parts.
"""
import sys
from pathlib import Path

import sympy as sp

V = {}
SYSTEM = []


def sym(name):
    if name not in V:
        V[name] = sp.Symbol(name, real=True)
    return V[name]


def let(name, expr):
    SYSTEM.append(sp.Eq(sym(name), expr, evaluate=False))
    return sym(name)


def vec(prefix, *names):
    return [let(f"{prefix}_{n}", e) for n, e in names]


s = sym
e = sp.Rational(1602176634, 10**28)
c = sp.Integer(299792458)
me = sp.Float("9.1093837015e-31", 30)
eps0 = sp.Float("8.8541878128e-12", 30)
mu0 = sp.Float("1.25663706212e-6", 30)
kB = sp.Rational(1380649, 10**29)
NA = sp.Integer(602214076) * sp.Integer(10)**15
mc2 = me*c**2


def dot(a, b): return sum(x*y for x, y in zip(a, b))
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def norm(a): return sp.sqrt(dot(a, a))
def sinh(x): return (sp.exp(x) - sp.exp(-x))/2
def cosh_minus_one_over(x):            # (cosh x - 1)/x, exact, no 0/0
    return sp.Piecewise((x/2 + x**3/24 + x**5/720, sp.Abs(x) < sp.Float("1e-3")),
                        (2*sinh(x/2)**2/x, True))
def sinh_over(x):                      # sinh(x)/x
    return sp.Piecewise((1 + x**2/6 + x**4/120, sp.Abs(x) < sp.Float("1e-3")), (sinh(x)/x, True))


def pick(solutions, at):
    """The root of sp.solve that is the physical branch, chosen at a sample point."""
    return min(solutions, key=lambda r: abs(complex(sp.N(r.subs(at)))))


# ---- timebase (triggered sweep): mode 0 armed, 1 sweeping, 2 flyback
mode, phase = s("mode"), s("phase")
# trigger: this sample at/after the level on the chosen slope, the previous one before it
armed_hit = sp.Piecewise((sp.Piecewise((1, s("trigger_slope")*(s("signal_previous") - s("trigger_level")) < 0),
                                       (0, True)),
                          s("trigger_slope")*(s("signal") - s("trigger_level")) >= 0), (0, True))
sw = let("sweep_phase", phase + s("dt")/s("sweep_time"))
fb = let("flyback_phase", phase + s("dt")/s("flyback_time"))
let("mode_next", sp.Piecewise((armed_hit, sp.Eq(mode, 0)),
                              (sp.Piecewise((2, sw >= 1), (1, True)), sp.Eq(mode, 1)),
                              (sp.Piecewise((0, fb >= 1), (2, True)), True)))
let("phase_next", sp.Piecewise((0, sp.Eq(mode, 0)),
                               (sp.Piecewise((0, sw >= 1), (sw, True)), sp.Eq(mode, 1)),
                               (sp.Piecewise((0, fb >= 1), (fb, True)), True)))
sweep = let("sweep_drive", sp.Piecewise((-s("sweep_amplitude"), sp.Eq(mode, 0)),
                                        (s("sweep_amplitude")*(2*phase - 1), sp.Eq(mode, 1)),
                                        (s("sweep_amplitude")*(1 - 2*phase), True)))
blank = let("blank", sp.Piecewise((0, sp.Eq(mode, 1)), (1, True)))


# ---- deflection amplifiers: y'' + 2 sigma y' + (sigma^2+omega^2)(y - g u) = 0, or slewing at S
def amplifier(axis, drive):
    y, v, g = s(f"{axis}_plate"), s(f"{axis}_plate_rate"), s(f"{axis}_gain")
    sig, om, t, S = s("decay_rate"), s("ringing_frequency"), s("dt"), s("slew_limit")
    e0 = y - g*drive
    lin = let(f"{axis}_linear", g*drive + sp.exp(-sig*t)*(e0*sp.cos(om*t) + (v + sig*e0)/om*sp.sin(om*t)))
    lin_rate = sp.exp(-sig*t)*(v*sp.cos(om*t) - (sig*v + (sig**2 + om**2)*e0)/om*sp.sin(om*t))
    step = lin - y
    slewing = sp.Abs(step) > S*t
    direction = sp.Piecewise((1, step >= 0), (-1, True))
    let(f"{axis}_plate_next", sp.Piecewise((y + direction*S*t, slewing), (lin, True)))
    let(f"{axis}_plate_rate_next", sp.Piecewise((direction*S, slewing), (lin_rate, True)))
    return y + s(f"{axis}_position_voltage")


vy = let("y_deflection_voltage", amplifier("y", s("signal")))
vx = let("x_deflection_voltage", amplifier("x", sweep))

# ---- supply and gun: the grounded outer coating and the anode inner coating are the filter capacitor
Va = s("anode_voltage")
grid = s("grid_voltage") - blank*s("blanking_voltage")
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

# ---- yoke: cos-theta saddle pair (uniform field mu0*N*I/(4a)), ferrite image factor, rigid placement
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
r3 = [x3, y3, z3]
p3 = [px, py, pz3]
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
r5 = vec("yoke_exit", *zip("xyz", [r4[i] + R*(u[i]*S_exit + w[i]*(1 - C_exit)) + bh[i]*p_par/pperp_mag*R*phi
                                   for i in range(3)]))
p5 = vec("p_after_yoke", *zip("xyz", [pperp_mag*(u[i]*C_exit + w[i]*S_exit) + p_par*bh[i] for i in range(3)]))

# ---- drift inside the anode coating: no E; shielded earth field + trace-rotation coil, first order
Bd = [s("earth_bx")/s("shield_factor"), s("earth_by")/s("shield_factor"),
      s("earth_bz")/s("shield_factor") + mu0*s("rotation_turns")*s("rotation_current")/s("rotation_length")]
vel = vec("velocity", *zip("xyz", [c**2*pi/Etot for pi in p5]))
apex = [0, 0, s("screen_z")]
Rf = s("faceplate_radius")
Q = [r5[i] - apex[i] for i in range(3)]
t = sp.Symbol("t_hit", real=True)
hit_roots = sp.solve(sp.Eq(dot([Q[i] + vel[i]*t for i in range(3)], [Q[i] + vel[i]*t for i in range(3)])
                           + 2*Rf*(Q[2] + vel[2]*t), 0), t)
sample = {r5[0]: 0, r5[1]: 0, r5[2]: sp.Float("0.3"), vel[0]: 0, vel[1]: 0, vel[2]: sp.Float("3e7"),
          s("screen_z"): sp.Float("0.5"), Rf: sp.Float("1.0")}
t0 = let("flight_time", min(hit_roots, key=lambda r: abs(complex(sp.N(r.subs(sample))) - 0.2/3e7)))
force = [-e*f for f in cross(vel, Bd)]
kick = [f*t0**2/(2*gamma*me) for f in force]
normal0 = [(r5[i] + vel[i]*t0 - apex[i])/Rf + (1 if i == 2 else 0) for i in range(3)]
slide = dot(normal0, kick)/dot(normal0, vel)
hit = vec("hit", *zip("xyz", [r5[i] + vel[i]*t0 + kick[i] - vel[i]*slide for i in range(3)]))
p6 = [p5[i] + force[i]*t0 for i in range(3)]
normal = vec("normal", *zip("xyz", [(hit[i] - apex[i])/Rf + (1 if i == 2 else 0) for i in range(3)]))
cos_i = let("cos_incidence", dot(p6, normal)/norm(p6))
stretch = vec("stretch", *zip("xy", [p6[i]/norm(p6) - cos_i*normal[i] for i in range(2)]))

# ---- what the viewer sees through the faceplate (Snell), spot size, aluminium (Bethe)
tg, ng = s("faceplate_thickness"), s("glass_index")
cos_b = sp.sqrt(1 - (1 - normal[2]**2)/ng**2)
zhat = [0, 0, 1]
seen = vec("screen", *zip("xy", [hit[i] + tg*normal[i] + tg*(zhat[i] - normal[2]*normal[i])/(ng*cos_b)
                                 for i in range(2)]))
path = let("beam_path", norm([hit[0], hit[1], hit[2] - s("lens_z")]))
sig_x = let("sigma_x", sp.sqrt(wx**2 + (ax*(path - fx))**2))
sig_y = let("sigma_y", sp.sqrt(wy**2 + (ay*(path - fy))**2))
ne = s("aluminium_density")*NA*s("aluminium_z")/s("aluminium_a")
kb = 2*sp.pi*e**4*ne/(4*sp.pi*eps0)**2
slant = s("aluminium_thickness")/cos_i
T = e*Va
loss1 = 2*kb*slant*sp.log(sp.Max(sp.Float("1.166")*T/s("aluminium_excitation"), 1))
T1 = let("energy_mid_aluminium", sp.sqrt(sp.Max(T**2 - loss1, 0)))
loss2 = 2*kb*slant*sp.log(sp.Max(sp.Float("1.166")*(T + T1)/2/s("aluminium_excitation"), 1))
T2 = let("energy_into_phosphor", sp.sqrt(sp.Max(T**2 - loss2, 0)))
Edep = let("deposited_energy", I*s("sample_interval")/e*T2)

# ---- landing spot into this texel (oblique stretch)
cc_ = cos_i
Pm = sp.eye(2) + sp.Matrix(stretch)*sp.Matrix(stretch).T/(cc_*(1 + cc_))
Sig = Pm*sp.diag(sig_x**2, sig_y**2)*Pm.T
S00, S01, S11 = let("spot_xx", Sig[0, 0]), let("spot_xy", Sig[0, 1]), let("spot_yy", Sig[1, 1])
det = let("spot_det", S00*S11 - S01**2)
dx, dy = s("texel_x") - seen[0], s("texel_y") - seen[1]
quad = (S11*dx**2 - 2*S01*dx*dy + S00*dy**2)/det
Etex = let("texel_energy", Edep/(2*sp.pi*sp.sqrt(det))*sp.exp(-quad/2)*s("texel_area"))

# ---- phosphor: aging, saturating capture, allowed + bimolecular trap emission
tau, kbm = s("fast_lifetime"), s("bimolecular_rate")
eta = s("initial_efficiency")/(1 + s("aging_coefficient")*s("dose"))
th, ta = s("hit_time"), s("frame_interval") - s("hit_time")
f1 = let("fast_at_hit", s("fast_population")*sp.exp(-th/tau))
s1 = let("slow_at_hit", s("slow_population")/(1 + kbm*s("slow_population")*th))
free = let("free_centres", s("center_count") - f1 - s1)
offered = eta*Etex/s("excitation_energy")
X = let("excited", sp.Piecewise((free*(1 - sp.exp(-offered/free)), free > 0), (0, True)))
f2 = f1 + (1 - s("trap_branching"))*X
s2 = s1 + s("trap_branching")*X
fe = let("fast_population_next", f2*sp.exp(-ta/tau))
se = let("slow_population_next", s2/(1 + kbm*s2*ta))
let("dose_next", s("dose") + Etex)
let("luminance", (s("fast_population") + s("slow_population") + X - fe - se)/s("frame_interval"))


# A serial kernel sequence: each stage is one law.  Its outputs are columns
# the later stages read as inputs; inside a stage every intermediate is
# inlined (one invocation is one simultaneous transition).
def xyz(name): return [f"{name}_{a}" for a in "xyz"]
STAGES = (
    ("crt_timebase", ["mode_next", "phase_next", "sweep_drive", "blank"]),
    ("crt_amplifiers", ["x_plate_next", "x_plate_rate_next", "y_plate_next", "y_plate_rate_next",
                        "x_deflection_voltage", "y_deflection_voltage"]),
    ("crt_supply", ["beam_current", "anode_voltage_next", "gamma", "p0", "total_energy"]),
    ("crt_optics", ["focus_x", "focus_y", "alpha_x", "alpha_y", "waist_x", "waist_y"]),
    ("crt_y_plates", ["py_plates", "y_at_x_plates", "pz_after_y_plates"]),
    ("crt_x_plates", ["px_plates", "x_after_x_plates", "y_after_x_plates", "z_after_x_plates",
                      "pz_after_x_plates"]),
    ("crt_yoke_field", xyz("yoke_field") + xyz("yoke_axis")),
    ("crt_yoke_entry", xyz("yoke_entry") + ["yoke_field_magnitude", "p_along_field"]
                       + xyz("p_across_field") + ["p_across_magnitude"]),
    ("crt_yoke_turn", xyz("yoke_turn_direction") + ["yoke_radius_of_curvature", "axis_along_u",
                                                   "axis_along_w"]),
    ("crt_yoke_solve", ["yoke_sin_turn", "yoke_cos_turn", "yoke_half_turn"]),
    ("crt_yoke_angle", ["yoke_turn_angle"]),
    ("crt_yoke_exit", xyz("yoke_exit") + xyz("p_after_yoke")),
    ("crt_flight", xyz("velocity") + ["flight_time"]),
    ("crt_hit", xyz("hit")),
    ("crt_landing", xyz("normal") + ["cos_incidence", "stretch_x", "stretch_y", "screen_x",
                                     "screen_y", "beam_path"]),
    ("crt_aluminium", ["deposited_energy"]),
    ("crt_spot", ["sigma_x", "sigma_y"]),
    ("crt_texel", ["texel_energy"]),
    ("crt_phosphor", ["fast_population_next", "slow_population_next", "dose_next", "luminance"]),
)


def stage_laws():
    definitions = {eq.lhs: eq.rhs for eq in SYSTEM}
    laws, earlier = {}, set()
    for stage, outputs in STAGES:
        memo = {}

        def expand(symbol):
            if symbol not in definitions or str(symbol) in earlier:
                return symbol
            if symbol not in memo:
                rhs = definitions[symbol]
                memo[symbol] = rhs.xreplace({f: expand(f) for f in rhs.free_symbols})
            return memo[symbol]

        laws[stage] = tuple(sp.Eq(sym(n), expand(sym(n)), evaluate=False) for n in outputs)
        earlier |= set(outputs)
    return laws


if __name__ == "__main__":
    import time
    from src.compiler.native_package import pieces_from_equations
    out = Path(sys.argv[1])
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    t0 = time.time()
    laws = stage_laws()
    print(f"[{time.time()-t0:7.1f}s] {len(laws)} stage laws built", flush=True)
    for stage, equations in laws.items():
        if only and stage not in only:
            continue
        inputs = sorted({str(f) for eq in equations for f in eq.rhs.free_symbols})
        print(f"[{time.time()-t0:7.1f}s] {stage}: {len(equations)} out, {len(inputs)} in, "
              f"ops {sum(sp.count_ops(eq.rhs) for eq in equations)}", flush=True)
        piece = pieces_from_equations({stage: equations}, int(__import__("os").environ.get("CRT_BATCH", "4096")), directory=out / stage)[stage]
        piece.save(out / f"{stage}.native.piece", retain_compilation=True)
        print(f"[{time.time()-t0:7.1f}s] {stage}: native {Path(piece.artifact.library_path).name}", flush=True)
