"""The envelope the beam flies through and lands on: the drift inside the
anode coating (no E; the shielded earth field and the trace-rotation coil,
first order), the hit on the curved faceplate, what the viewer sees through
the glass (Snell), the spot's size and the aluminium backing's loss (Bethe).

Reads the deflector's `deflected_*` beam state and the emitter's beam;
writes the landing the screen reads: `screen_{x,y}`, `stretch_{x,y}`,
`cos_incidence`, `sigma_{x,y}`, `deposited_energy`. Moved from crt_scope_law
(2026-12-09); see crt_law_kit.
"""
import sympy as sp

from crt_law_kit import LawSystem, NA, c, cross, dot, e, eps0, me, mu0, norm, s, xyz

LAW = LawSystem()
let, vec = LAW.let, LAW.vec
r5 = [s(n) for n in xyz("deflected")]
p5 = [s(n) for n in xyz("deflected_p")]
Etot, gamma, I, Va = s("total_energy"), s("gamma"), s("beam_current"), s("anode_voltage")
wx, wy, ax, ay, fx, fy = (s(n) for n in ("waist_x", "waist_y", "alpha_x", "alpha_y",
                                         "focus_x", "focus_y"))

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

STAGES = (
    ("crt_flight", xyz("velocity") + ["flight_time"]),
    ("crt_hit", xyz("hit")),
    ("crt_landing", xyz("normal") + ["cos_incidence", "stretch_x", "stretch_y", "screen_x",
                                     "screen_y", "beam_path"]),
    ("crt_aluminium", ["deposited_energy"]),
    ("crt_spot", ["sigma_x", "sigma_y"]),
)


def stage_laws():
    return LAW.stage_laws(STAGES)
