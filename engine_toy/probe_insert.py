"""The scope probe insert: the boards between a probe tip and the scope's yoke.

Each stage is an `InsertBoard` (signal_ports.py): a SymPy law over named
columns, compiled through Turing into a Nodus law row. A stage's law is its
DEFINING equation -- Kirchhoff's laws over the stage's parts, a transfer
function's differential equation -- and SymPy solves it (``dsolve``,
``solve``). What SymPy returns is the law; nothing here is solved by hand.

Every stage advances one sample interval ``dt`` with its input HELD over the
interval (the canvas delivers one value per sample), so the law is the exact
solution of its equation over that interval, and a stage's state is the
solution's values at the interval's end, carried back on a FIFO.

The stages, in the order a dream scope's probe path runs them:

- ``probe_attenuator``: the compensated divider (1x / 10x / 100x), its trim the
  tip capacitance. R1 C1 = R2 C2 is flat; more overshoots, less rounds.
- ``probe_ground_lead``: the ground lead's inductance ringing against the
  probe's input capacitance -- a spring tip, or a 15 cm clip lead.
- ``probe_front_end``: offset, fine gain, invert, into an amplifier's rails.
- ``probe_crossover``: one causal Linkwitz-Riley crossover (spectral-analyzer
  crossover.py's ``1/(1 + (f/fc)^order)`` magnitude, made causal as
  ``1/B(s)^2`` with ``B`` the Butterworth polynomial of order/2): the lowpass
  is the bandwidth limit, the highpass ``input - lowpass`` is AC coupling,
  and boards composed on FIFOs as crossover.py's tree are the band outputs,
  which sum back to the input exactly.

Tip protection (series resistance, Shockley clamp diodes, the fuse) is the
protector of signal_ports.py until its clamp is settled.
"""
from __future__ import annotations

import sympy as sp

from signal_ports import InsertBoard

T = sp.Symbol("t", nonnegative=True)


def _r(name):
    return sp.Symbol(name, real=True)


def _p(name):
    return sp.Symbol(name, positive=True)


def _eq(name, value):
    return sp.Eq(_r(name), value, evaluate=False)


# ------------------------------------------------------------ tip clamp
CLAMP_NEWTON_STEPS = 2


def tip_clamp_equations(steps: int = CLAMP_NEWTON_STEPS):
    """Series resistance into the probe node, Shockley diodes to the +/- clamp rails.

    Kirchhoff's current law at the node, F(v) = 0, with both diodes and the
    node's load. Two diodes have no closed form, so the law is SymPy's own
    one-diode solution (``LambertW``) of whichever diode the input's sign makes
    conduct, then ``steps`` Newton steps on the full two-diode F, each step
    ``J dv = -F`` solved by AbstractTensor's solver (``linear_solve``). The
    steps are substituted into one expression: a law invocation is one
    simultaneous transition and its outputs may not be read as its inputs
    (``compile_sympy_equations``), so the iterates are not columns. Against
    mpmath ``findroot`` at 50 digits,
    -30..30 V: 2 steps 3.5e-23 relative, 3 steps 1.3e-39.

    The seed's ``exp`` overflows in double once the input is about 32 V past
    a rail (its exponent is roughly v / (n Vt)).
    """
    from src.common.tensors.symbolic_linalg import linear_solve

    vin = _r("probe_voltage")
    Rs, Rin, Is, n, Vt, Vc = (_p(x) for x in (
        "clamp_series_resistance", "clamp_load_resistance", "diode_saturation_current",
        "diode_ideality", "thermal_voltage", "clamp_rail"))
    a = n*Vt
    v = sp.Symbol("clamp_node_iterate", real=True)
    up = Is*(sp.exp((v - Vc)/a) - 1)              # node -> +rail diode
    down = Is*(sp.exp((-Vc - v)/a) - 1)           # -rail -> node diode
    kcl = (vin - v)/Rs - v/Rin - up + down
    # SymPy states the -rail seed with exp(... + i pi (Rin + Rs) n Vt / (n Vt (Rin + Rs))),
    # i.e. a factor e^(i pi) = -1. Cancelling each exponent and splitting the
    # exponential is an identity that leaves a real expression.
    def real_form(expression):
        def split(z):
            terms = sp.Add.make_args(sp.expand(z))
            imaginary = sp.simplify(sp.Add(*(t for t in terms if t.has(sp.I))))
            return sp.exp(sp.Add(*(t for t in terms if not t.has(sp.I))))*sp.exp(imaginary)
        return expression.replace(sp.exp, split)
    seed_up = real_form(sp.solve(sp.Eq((vin - v)/Rs - v/Rin - up, 0), v)[0])
    seed_down = real_form(sp.solve(sp.Eq((vin - v)/Rs - v/Rin + down, 0), v)[0])
    # A 0/1 indicator, not a condition: the unused seed is finite (its exp is small).
    positive = sp.Piecewise((1, vin >= 0), (0, True))
    seed = positive*seed_up + (1 - positive)*seed_down
    newton = v + linear_solve(sp.Matrix([kcl]).jacobian([v]), sp.Matrix([-kcl]))[0]
    node = seed
    for _ in range(steps):
        node = newton.xreplace({v: node})
    return (
        _eq("clamp_voltage", node),
        _eq("clamp_current", (vin - node)/Rs),
        _eq("clamp_residual", kcl.subs(v, node)),
    )


TIP_CLAMP = InsertBoard(
    key="probe_tip_clamp", label="probe tip clamp (series R, Shockley diodes to the rails)",
    signal_input="probe_voltage", signal_outputs=("clamp_voltage", "clamp_current", "clamp_residual"),
    state={},
    # 1N4148-class small-signal diodes (Is 2.52 nA, n 1.752) at 300 K, 1 kohm series, +/-5 V rails.
    parameters={"clamp_series_resistance": 1.0e3, "clamp_load_resistance": 1.0e6,
                "diode_saturation_current": 2.52e-9, "diode_ideality": 1.752,
                "thermal_voltage": 0.025852, "clamp_rail": 5.0},
    equations=tip_clamp_equations,
    note="clamp_residual is the KCL left after the Newton steps",
)


# ------------------------------------------------------------ compensated attenuator
def attenuator_equations():
    """The probe's divider: tip R1 || C1 in series, the scope's input R2 || C2 to ground.

    The state is the charge on the scope node, Q = C2 v - C1 (vin - v): it is
    continuous when the held probe voltage steps, so the node voltage at the
    interval's start is solved from it (the capacitive divide). Kirchhoff's
    current law at the node over the interval is solved by SymPy, and the
    charge at the interval's end is the next state.
    """
    R1, C1, R2, C2, dt = (_p(n) for n in ("tip_resistance", "tip_capacitance",
                                          "input_resistance", "input_capacitance", "dt"))
    vin, charge = _r("probe_voltage"), _r("attenuator_node_charge")
    v = sp.Function("v")
    node_charge = lambda voltage: C2*voltage - C1*(vin - voltage)  # noqa: E731
    u = sp.Symbol("u")
    start = sp.solve(sp.Eq(node_charge(u), charge), u)[0]
    kcl = sp.Eq((vin - v(T))/R1 + C1*sp.diff(vin - v(T), T), v(T)/R2 + C2*sp.diff(v(T), T))
    nxt = sp.dsolve(kcl, v(T), ics={v(0): start}).rhs.subs(T, dt)
    return (
        _eq("attenuator_voltage_next", nxt),
        _eq("attenuator_node_charge_next", node_charge(nxt)),
    )


# 10:1 passive probe, textbook values: 9 Mohm tip into the scope's 1 Mohm || 15 pF
# (input plus cable), compensated by a trim of 15/9 pF.
ATTENUATOR_PRESETS = {
    "1x":   {"tip_resistance": 300.0, "tip_capacitance": 1.0e-9},
    "10x":  {"tip_resistance": 9.0e6, "tip_capacitance": 15.0e-12/9.0},
    "100x": {"tip_resistance": 99.0e6, "tip_capacitance": 15.0e-12/99.0},
}

ATTENUATOR = InsertBoard(
    key="probe_attenuator", label="probe attenuator (1x / 10x / 100x, compensation trim)",
    signal_input="probe_voltage", signal_outputs=("attenuator_voltage_next",),
    state={"attenuator_node_charge": "attenuator_node_charge_next"},
    parameters={**ATTENUATOR_PRESETS["10x"], "input_resistance": 1.0e6, "input_capacitance": 15.0e-12,
                "attenuator_node_charge": 0.0},
    equations=attenuator_equations,
    note="the trim is tip_capacitance: R1 C1 = R2 C2 is flat, more overshoots, less rounds",
)


# ------------------------------------------------------------ ground lead
def ground_lead_equations():
    """The ground lead's inductance and resistance in the loop that charges the probe's input.

    Kirchhoff's voltage law round the loop and the current law at the input,
    the source held over the interval, solved by SymPy as one system:
    L di/dt = v_s - R_g i - v,  C dv/dt = i - v / R_in.
    """
    L, Rg, C, Rin, dt = (_p(n) for n in ("ground_lead_inductance", "ground_lead_resistance",
                                         "probe_input_capacitance", "probe_input_resistance", "dt"))
    vs, i0, v0 = _r("source_voltage"), _r("lead_current"), _r("lead_voltage")
    i, v = sp.Function("i"), sp.Function("v")
    loop = (sp.Eq(L*sp.diff(i(T), T), vs - Rg*i(T) - v(T)),
            sp.Eq(C*sp.diff(v(T), T), i(T) - v(T)/Rin))
    solution = {each.lhs: each.rhs for each in sp.dsolve(loop, [i(T), v(T)], ics={i(0): i0, v(0): v0})}
    return (
        _eq("lead_voltage_next", solution[v(T)].subs(T, dt)),
        _eq("lead_current_next", solution[i(T)].subs(T, dt)),
    )


GROUND_LEAD_PRESETS = {
    "spring": {"ground_lead_inductance": 5.0e-9, "ground_lead_resistance": 0.02},
    "clip_15cm": {"ground_lead_inductance": 150.0e-9, "ground_lead_resistance": 0.1},
}

GROUND_LEAD = InsertBoard(
    key="probe_ground_lead", label="probe ground lead (spring / 15 cm clip)",
    signal_input="source_voltage", signal_outputs=("lead_voltage_next",),
    state={"lead_current": "lead_current_next", "lead_voltage": "lead_voltage_next"},
    parameters={**GROUND_LEAD_PRESETS["clip_15cm"], "probe_input_capacitance": 15.0e-12/10.0,
                "probe_input_resistance": 10.0e6, "lead_current": 0.0, "lead_voltage": 0.0},
    equations=ground_lead_equations,
    note="probe_input_capacitance is the probe's as the source sees it (C1 C2 / (C1 + C2) for the divider)",
)


# ------------------------------------------------------------ active front end
def front_end_equations():
    """Offset, fine gain and invert into an amplifier whose output cannot pass its rails."""
    v, gain, offset, invert, rail = (_r(n) for n in ("front_end_input", "front_end_gain", "front_end_offset",
                                                    "front_end_invert", "front_end_rail"))
    wanted = (1 - 2*invert)*gain*(v + offset)            # invert is 0 or 1
    return (
        _eq("front_end_output", sp.Min(sp.Max(wanted, -rail), rail)),
        _eq("front_end_overrange", sp.Piecewise((1, sp.Abs(wanted) > rail), (0, True))),
    )


FRONT_END = InsertBoard(
    key="probe_front_end", label="probe front end (offset, gain, invert, rails)",
    signal_input="front_end_input", signal_outputs=("front_end_output", "front_end_overrange"),
    state={},
    parameters={"front_end_gain": 1.0, "front_end_offset": 0.0, "front_end_invert": 0.0,
                "front_end_rail": 12.0},
    equations=front_end_equations,
)


# ------------------------------------------------------------ causal Linkwitz-Riley crossover
def butterworth(k, s):
    """The Butterworth polynomial of order ``k``: its roots are the left half of the unit circle."""
    pairs = sp.prod([s**2 - 2*sp.cos(sp.pi*(2*j + k - 1)/(2*k))*s + 1 for j in range(1, k//2 + 1)])
    return pairs*((s + 1) if k % 2 else 1)


def crossover_equations(order: int = 4):
    """One causal Linkwitz-Riley crossover of ``order`` at ``crossover_frequency``.

    The lowpass is H(s) = 1/B(s)^2, s in units of the crossover's angular
    frequency, whose magnitude is crossover.py's 1/(1 + (f/fc)^order). Its
    defining equation is B(D)^2 y = u, D the derivative in scaled time
    tau = 2 pi fc t, u held over the interval; SymPy solves it from the state
    (y and its first order-1 derivatives) and the state is the solution's
    derivatives at tau = 2 pi fc dt. The highpass is the input minus the
    lowpass, as crossover.py builds it, so the two sum to the input exactly.
    """
    if order < 2 or order % 2:
        raise ValueError(f"order must be a positive even integer, got {order}")
    s = sp.Symbol("s")
    fc, dt = _p("crossover_frequency"), _p("dt")
    u = _r("crossover_input")
    z = [_r(f"crossover_state_{n}") for n in range(order)]
    y = sp.Function("y")
    poly = sp.Poly(sp.expand(butterworth(order//2, s)**2), s)
    ode = sp.Eq(sum(c*sp.diff(y(T), T, n) if n else c*y(T) for (n,), c in poly.terms()), u)
    ics = {y(0): z[0], **{sp.diff(y(T), T, n).subs(T, 0): z[n] for n in range(1, order)}}
    solution = sp.dsolve(ode, y(T), ics=ics).rhs
    tau = 2*sp.pi*fc*dt
    nxt = [sp.diff(solution, T, n).subs(T, tau) for n in range(order)]
    return (
        _eq("crossover_lowpass", nxt[0]),
        _eq("crossover_highpass", u - nxt[0]),
        *(_eq(f"crossover_state_{n}_next", nxt[n]) for n in range(order)),
    )


def crossover_board(order: int = 4, frequency: float = 20.0e6) -> InsertBoard:
    """A crossover board: bandwidth limit (lowpass), AC coupling (highpass), or one split of a band tree."""
    return InsertBoard(
        key=f"probe_crossover_lr{order}", label=f"Linkwitz-Riley crossover, order {order}",
        signal_input="crossover_input", signal_outputs=("crossover_lowpass", "crossover_highpass"),
        state={f"crossover_state_{n}": f"crossover_state_{n}_next" for n in range(order)},
        parameters={"crossover_frequency": float(frequency),
                    **{f"crossover_state_{n}": 0.0 for n in range(order)}},
        equations=lambda: crossover_equations(order),
        note="lowpass + highpass = input; crossover.py's tree of these is the band outputs",
    )


BANDWIDTH_LIMIT = crossover_board(4, 20.0e6)            # the scope's 20 MHz BW limit
AC_COUPLING = crossover_board(2, 3.5)                  # its highpass: AC coupling's corner


STAGES = (TIP_CLAMP, ATTENUATOR, GROUND_LEAD, FRONT_END, BANDWIDTH_LIMIT)
