"""Yoke driver board: SymPy laws for the two deflection drivers, compiled by
native_package.pieces_from_equations (SymPy -> AbstractTensor -> native).

One row = one board instance advancing one sample interval dt.  Every port
is a column: inputs, parameters, state (x) and next state (x_next), so a
Nodus canvas can wire the ports with FIFOs and feed the state ports back.

Vertical: current-feedback power amplifier (open-loop gain A, rails +-Vcc,
sense resistor Rs) into the vertical yoke (Lv, Rv).  The input is held over
the interval (it is a sampled packet); within the interval the yoke current
obeys the exact piecewise-linear ODE
    Lv di/dt = clamp(A (u - Rs i), -Vcc, Vcc) - (Rv + Rs) i
including the instants it enters or leaves rail clipping.

Horizontal: flyback output stage.  A free-running oscillator opens the
switch once per period; the yoke (Lh, Rh), returned to the S capacitor held
at Vs, then rings with the retrace capacitor Cr (the flyback pulse) until the
collector returns to 0 V, where the damper clamps it and the trace resumes
(L di/dt = Vs - R i).  The switch is closed again by then (ideal drive).
Retrace end is the root of the exact collector voltage, found by Newton from
pi/omega_d; the root's residual is an output port. The switch's drive is the
free-running oscillator or, with h_external_drive, an edge time supplied by a
receiver board's sync-locked oscillator (h_drive_edge_time).

Moved unchanged from E:/SpeakToMe/temp/crt-scope/boards/yoke_driver_board.py (2026-12-03). The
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


s = sym
TINY = sp.Float("1e-300")
dt = s("dt")


def phi(x):
    """(1 - exp(-x))/x, exact, no 0/0 at x -> 0."""
    return sp.Piecewise((1 - x/2 + x**2/6 - x**3/24 + x**4/120, sp.Abs(x) < sp.Float("1e-3")),
                        ((1 - sp.exp(-x))/x, True))


# ---------------------------------------------------------------- vertical
u, i0 = s("v_input"), s("v_yoke_current")
A, Vcc, Rs = s("amp_gain"), s("amp_rail"), s("sense_resistance")
Lv, Rv = s("v_yoke_inductance"), s("v_yoke_resistance")
Rt = Rv + Rs
G = Rt + A*Rs
i_hi = (u - Vcc/A)/Rs            # below: drive clipped at +Vcc
i_lo = (u + Vcc/A)/Rs            # above: drive clipped at -Vcc
REGIME = {"hi": (Vcc/Rt, Lv/Rt), "lin": (A*u/G, Lv/G), "lo": (-Vcc/Rt, Lv/Rt)}


def relax(i, regime, t):
    T, tau = REGIME[regime]
    return T + (i - T)*sp.exp(-t/tau)


def cross(i, b, regime):
    """Time for the regime's exponential to carry i to the boundary b (b between i and target)."""
    T, tau = REGIME[regime]
    return tau*(sp.log(sp.Max(sp.Abs(i - T), TINY)) - sp.log(sp.Max(sp.Abs(b - T), TINY)))


def from_lin(i, t, toward):
    """Linear regime for time t, moving toward `toward` ('lo' upward, 'hi' downward) if it leaves."""
    T, _ = REGIME["lin"]
    b = i_lo if toward == "lo" else i_hi
    leaves = (T > i_lo) if toward == "lo" else (T < i_hi)
    t2 = cross(i, b, "lin")
    return sp.Piecewise((sp.Piecewise((relax(i, "lin", t), t2 >= t), (relax(b, toward, t - t2), True)), leaves),
                        (relax(i, "lin", t), True))


def from_clip(i, t, regime):
    """Clipped regime for time t; if its target lies past the band edge, cross into the linear band."""
    T, _ = REGIME[regime]
    b, other = (i_hi, "lo") if regime == "hi" else (i_lo, "hi")
    stays = (T <= i_hi) if regime == "hi" else (T >= i_lo)
    t1 = cross(i, b, regime)
    return sp.Piecewise((relax(i, regime, t), stays),
                        (sp.Piecewise((relax(i, regime, t), t1 >= t), (from_lin(b, t - t1, other), True)), True))


i1 = let("v_yoke_current_next", sp.Piecewise(
    (from_clip(i0, dt, "hi"), i0 < i_hi),
    (from_clip(i0, dt, "lo"), i0 > i_lo),
    (sp.Piecewise((from_lin(i0, dt, "lo"), REGIME["lin"][0] > i_lo),
                  (from_lin(i0, dt, "hi"), REGIME["lin"][0] < i_hi),
                  (relax(i0, "lin", dt), True)), True)))
let("v_amp_output", sp.Min(sp.Max(A*(u - Rs*i1), -Vcc), Vcc))

# -------------------------------------------------------------- horizontal
mode, ih, tau_r = s("h_mode"), s("h_yoke_current"), s("h_retrace_elapsed")
i_launch, T_r, osc = s("h_launch_current"), s("h_retrace_time"), s("osc_phase")
fh, Vs, Lh, Rh, Cr = s("h_frequency"), s("s_cap_voltage"), s("h_yoke_inductance"), s("h_yoke_resistance"), \
    s("retrace_capacitance")
alpha = Rh/(2*Lh)
wd = sp.sqrt(1/(Lh*Cr) - alpha**2)
t = sp.Symbol("t", real=True)


def trace(i, tt):
    """Damper/switch clamp the collector at 0 V: Lh di/dt = Vs - Rh i."""
    x = Rh*tt/Lh
    return i*sp.exp(-x) + Vs*tt/Lh*phi(x)


def retrace_w(il, tt):
    """Collector voltage minus Vs during retrace, from launch (i = il, collector 0 V)."""
    return sp.exp(-alpha*tt)*(-Vs*sp.cos(wd*tt) + (il/Cr - alpha*Vs)/wd*sp.sin(wd*tt))


def retrace_i(il, tt):
    return (Cr*sp.diff(retrace_w(il, t), t)).subs(t, tt)


# The switch is opened by the drive oscillator. Free-running (the default,
# h_external_drive = 0) it is this board's own, at h_frequency. Driven
# (h_external_drive = 1) it is a receiver's sync-locked horizontal oscillator:
# h_drive_edge_time is when its edge falls, seconds into this interval (>= dt:
# no edge in this interval). Added 2026-12-09 for the TV receiver board
# (crt_tv_board); the free-running drive is unchanged.
t_edge = let("edge_time", sp.Piecewise((s("h_drive_edge_time"), s("h_external_drive") > 0),
                                       ((1 - osc)/fh, True)))
edge = let("edge_in_step", sp.Piecewise((sp.Piecewise((1, t_edge < dt), (0, True)), sp.Eq(mode, 0)), (0, True)))
launch = let("launch_current", sp.Piecewise((i_launch, sp.Eq(mode, 1)), (trace(ih, sp.Min(t_edge, dt)), True)))
let("osc_phase_next", osc + fh*dt - sp.floor(osc + fh*dt))

NEWTON = 4
tk = sp.pi/wd
for k in range(1, NEWTON + 1):
    g = Vs + retrace_w(launch, tk)
    tk = let(f"retrace_t{k}", tk - g/(retrace_i(launch, tk)/Cr))
T_new = tk

rem = T_r - tau_r
r_edge = dt - t_edge
done_i = retrace_i(i_launch, T_r)
let("h_mode_next", sp.Piecewise((sp.Piecewise((1, dt < rem), (0, True)), sp.Eq(mode, 1)), (edge, True)))
let("h_yoke_current_next", sp.Piecewise(
    (sp.Piecewise((retrace_i(i_launch, tau_r + dt), dt < rem), (trace(done_i, dt - rem), True)), sp.Eq(mode, 1)),
    (retrace_i(launch, r_edge), sp.Eq(edge, 1)),
    (trace(ih, dt), True)))
let("h_retrace_elapsed_next", sp.Piecewise(
    (sp.Piecewise((tau_r + dt, dt < rem), (0, True)), sp.Eq(mode, 1)), (r_edge, sp.Eq(edge, 1)), (0, True)))
let("h_launch_current_next", sp.Piecewise((launch, sp.Eq(edge, 1)), (i_launch, True)))
let("h_retrace_time_next", sp.Piecewise((T_new, sp.Eq(edge, 1)), (T_r, True)))
let("collector_voltage", sp.Piecewise(
    (sp.Piecewise((Vs + retrace_w(i_launch, tau_r + dt), dt < rem), (0, True)), sp.Eq(mode, 1)),
    (Vs + retrace_w(launch, r_edge), sp.Eq(edge, 1)),
    (0, True)))
residual = let("retrace_residual", (Vs + retrace_w(launch, T_new))/Vs)
# 1 when the interval's events fit the exact sequence: underdamped retrace; a
# retrace launched this interval has a return to 0 V (Newton root found: at
# small launch current the pulse is below Vs, the collector never returns and
# the damper never conducts - outside this board's model) and does not also end
# in this interval; no switch edge falls after a retrace end in the interval.
let("h_valid", sp.Piecewise(
    (0, 1/(Lh*Cr) - alpha**2 <= 0),
    (sp.Piecewise((0, r_edge >= T_new),
                  (sp.Piecewise((0, sp.Abs(residual) > sp.Float("1e-9")), (1, True)), True)), sp.Eq(edge, 1)),
    (sp.Piecewise((sp.Piecewise((0, t_edge < dt), (1, True)), dt >= rem), (1, True)), sp.Eq(mode, 1)),
    (1, True)))

STAGES = (
    ("yoke_vertical_amp", ["v_yoke_current_next", "v_amp_output"]),
    ("hout_edge", ["edge_time", "edge_in_step", "launch_current", "osc_phase_next"]),
    *((f"hout_newton_{k}", [f"retrace_t{k}"]) for k in range(1, NEWTON + 1)),
    ("hout_advance", ["h_mode_next", "h_yoke_current_next", "h_retrace_elapsed_next", "h_launch_current_next",
                      "h_retrace_time_next", "collector_voltage", "retrace_residual", "h_valid"]),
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


def symbolic_checks():
    """The closed forms solve their ODEs exactly (SymPy, before any compile)."""
    tt = sp.Symbol("tt", positive=True)
    i_s = sp.Symbol("i_s", real=True)
    x = Rh*tt/Lh
    tr = i_s*sp.exp(-x) + Vs*(1 - sp.exp(-x))/Rh                   # trace(), phi in exact form
    yield "trace ODE", sp.simplify(Lh*sp.diff(tr, tt) - (Vs - Rh*tr))
    yield "trace start", sp.simplify(tr.subs(tt, 0) - i_s)
    w, ir = retrace_w(i_s, tt), retrace_i(i_s, tt)
    yield "retrace Cr dw/dt = i", sp.simplify(Cr*sp.diff(w, tt) - ir)
    yield "retrace L di/dt + R i + w = 0", sp.simplify(Lh*sp.diff(ir, tt) + Rh*ir + w)
    yield "retrace start w = -Vs", sp.simplify(w.subs(tt, 0) + Vs)
    yield "retrace start i = i_s", sp.simplify(ir.subs(tt, 0) - i_s)
    ii = sp.Symbol("ii", real=True)
    for name, drive in (("hi", Vcc), ("lin", A*(u - Rs*ii)), ("lo", -Vcc)):
        rl = relax(ii, name, tt)
        yield f"vertical {name} ODE", sp.simplify(Lv*sp.diff(rl, tt) - (drive.subs(ii, rl) - Rt*rl))
    for name, b in (("hi", i_hi), ("lin", i_lo)):
        T, _ = REGIME[name]
        tc = REGIME[name][1]*sp.log((ii - T)/(b - T))
        yield f"vertical {name} crossing lands on boundary", sp.simplify(relax(ii, name, tc) - b)


if __name__ == "__main__":
    import os
    import time
    if sys.argv[1] == "check":
        for name, residual in symbolic_checks():
            print(f"{name:42s} {residual}")
        sys.exit()
    from src.compiler.native_package import pieces_from_equations
    out = Path(sys.argv[1])
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    batch = int(os.environ.get("BOARD_BATCH", "256"))
    t0 = time.time()
    laws = stage_laws()
    for stage, equations in laws.items():
        if only and stage not in only:
            continue
        inputs = sorted({str(f) for eq in equations for f in eq.rhs.free_symbols})
        print(f"[{time.time()-t0:7.1f}s] {stage}: {len(equations)} out, {len(inputs)} in, "
              f"ops {sum(sp.count_ops(eq.rhs) for eq in equations)}", flush=True)
        piece = pieces_from_equations({stage: equations}, batch, directory=out / stage)[stage]
        piece.save(out / f"{stage}.native.piece", retain_compilation=False)
        print(f"[{time.time()-t0:7.1f}s] {stage}: native {Path(piece.artifact.library_path).name}", flush=True)
