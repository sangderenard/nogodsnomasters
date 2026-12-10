"""The screen: the landing spot spread into each phosphor texel (oblique
stretch, swept along the sample's segment) and the phosphor itself (aging,
saturating capture, allowed + bimolecular trap emission). One phosphor.

Reads the envelope's landing (`screen_{x,y}`, `stretch_{x,y}`,
`cos_incidence`, `sigma_{x,y}`, `deposited_energy`); writes each texel's
`luminance`. Moved from crt_scope_law (2026-12-09); see crt_law_kit.
"""
import sympy as sp

from crt_law_kit import LawSystem, s
import crt_scope_panel as _panel

#: what a page draws this screen with: one frame of `samples` landings, a
#: `grid` x `grid` texel screen `span` metres across; the clock columns the
#: runtime sets from its step (dt) and its frame (samples * dt)
# A batch core runs all its rows every call, and the column-at-a-time batch
# lane streams every operation through memory: 1024 texel rows keep the
# columns in cache and waste at most 1023 rows a pass. Measured 2026-12-09
# against 16384 rows, same output to the bit: 588 -> 488 ns a row, and the
# sweep frame's deposit 20 -> 10 ms (its last call was mostly padding).
BATCH_ROWS = {"crt_texel": 1024, "crt_phosphor": 4096}

SCREEN = {"samples": _panel.SAMPLES, "grid": _panel.GRID, "span": _panel.SPAN,
          # the draw that runs this screen's texel and phosphor laws (engine_toy path)
          "draw": "crt_scope_web/scope_core.js",
          "clock": {"sample_interval": "dt", "frame_interval": "frame"},
          "landing": ["screen_x", "screen_y", "sigma_x", "sigma_y", "stretch_x", "stretch_y",
                      "cos_incidence", "deposited_energy"]}

LAW = LawSystem()
let = LAW.let
cos_i = s("cos_incidence")
stretch = [s("stretch_x"), s("stretch_y")]
sig_x, sig_y = s("sigma_x"), s("sigma_y")
seen = [s("screen_x"), s("screen_y")]
Edep = s("deposited_energy")

# ---- landing spot into this texel (oblique stretch)
cc_ = cos_i
Pm = sp.eye(2) + sp.Matrix(stretch)*sp.Matrix(stretch).T/(cc_*(1 + cc_))
Sig = Pm*sp.diag(sig_x**2, sig_y**2)*Pm.T
S00, S01, S11 = let("spot_xx", Sig[0, 0]), let("spot_xy", Sig[0, 1]), let("spot_yy", Sig[1, 1])
det = let("spot_det", S00*S11 - S01**2)
# Swept spot: over one sample interval the beam moves from the previous
# landing to this one, so the energy is the spot averaged along that segment,
# not deposited at its end (a dot per sample in fast X-Y). With d = texel -
# previous landing, v = this landing - previous, and the quadratic forms
# a = v'S^-1 v, b = v'S^-1 d, c = d'S^-1 d of the spot covariance S:
#   int_0^1 exp(-(a t^2 - 2 b t + c)/2) dt
#     = exp(-(c - b^2/a)/2) sqrt(pi/(2a)) [erf(sqrt(a/2)(1 - b/a)) + erf(sqrt(a/2) b/a)].
# A segment shorter than about 1e-3 of the spot (a < 1e-6) is the point spot.
def form(u, w): return (S11*u[0]*w[0] - S01*(u[0]*w[1] + u[1]*w[0]) + S00*u[1]*w[1])/det
prev = (s("screen_previous_x"), s("screen_previous_y"))
d = (s("texel_x") - prev[0], s("texel_y") - prev[1])
v = (seen[0] - prev[0], seen[1] - prev[1])
a_full, b_sw, c_sw = form(v, v), form(v, d), form(d, d)
swept = a_full > sp.Float("1e-6")
a_sw = sp.Piecewise((a_full, swept), (1, True))      # selected before its arithmetic
half_root = sp.sqrt(a_sw/2)
# sqrt(pi/2) as a 40-digit rational: a symbolic sqrt(pi) is spelled by the
# batch lane as a tensor kernel with a scalar result it has no arena for.
SQRT_HALF_PI = sp.Rational(str(sp.N(sp.sqrt(sp.pi/2), 40)))
along = (sp.exp(-(c_sw - b_sw**2/a_sw)/2)*SQRT_HALF_PI/sp.sqrt(a_sw)
         * (sp.erf(half_root*(1 - b_sw/a_sw)) + sp.erf(half_root*b_sw/a_sw)))
dx, dy = s("texel_x") - seen[0], s("texel_y") - seen[1]
point = sp.exp(-(S11*dx**2 - 2*S01*dx*dy + S00*dy**2)/det/2)
Etex = let("texel_energy", Edep/(2*sp.pi*sp.sqrt(det))*sp.Piecewise((along, swept), (point, True))
           * s("texel_area"))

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

STAGES = (
    ("crt_texel", ["texel_energy"]),
    ("crt_phosphor", ["fast_population_next", "slow_population_next", "dose_next", "luminance"]),
)


def stage_laws():
    return LAW.stage_laws(STAGES)
