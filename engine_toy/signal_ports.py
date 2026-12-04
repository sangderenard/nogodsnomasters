"""Signal ports: front-panel jacks a probe plugs into, with a switchable insert.

A device's signal input is a jack, the same `signal-jack` part the patch
panel is made of, with `signal-contact` ports. It is a NORMALLED INSERT JACK,
the mixer's insert point: the probe's signal goes out the SEND, through
whatever board is in the insert, and comes back on the RETURN fully wet --
the board's output is all the device sees. With nothing in the insert the
jack's normal contact closes and the probe reaches the device untouched;
that is the PASS-THROUGH, and a jack only does it when it is switched to it.
A jack is built with the PROTECTOR in its insert: a gain stage with rails,
then a fuse in series with the device's own load.

This module only DECLARES. The signal runs on a Nodus canvas -- one headless
canvas run, a KPN whose FIFOs are the wires -- not in the machine sim, so no
machine tick carries a sample. Each insert board is a SymPy law; the law is
compiled through Turing into a Nodus law row whose ports are the law's
columns, and a board's state is its next-state outputs carried back to its
inputs on a FIFO.

Nothing audible exists unless it is declared: a DAC, an amplifier, a
speaker are parts with laws of their own, added when something needs them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import sympy as sp

SIGNAL_PATH = "unbalanced-signal-path"
PASS_THROUGH = "pass-through"


# ---------------------------------------------------------------- inserts
@dataclass(frozen=True)
class InsertBoard:
    """One board an insert can hold: a SymPy law over named columns."""

    key: str
    label: str
    signal_input: str                     # the column the SEND feeds
    signal_outputs: tuple[str, ...]       # the columns the RETURN carries to the device
    state: dict                           # state column -> its next-state column
    parameters: dict                      # parameter column -> default value
    equations: object = None              # () -> tuple of sympy.Eq, in output order
    note: str = ""

    def law(self) -> tuple:
        return tuple(self.equations()) if self.equations is not None else ()


def _symbols(*names):
    return [sp.Symbol(n, real=True) for n in names]


def protector_equations():
    """Gain stage with rails, then a fuse in series with the device load.

    Per sample interval dt, with the probe voltage held over it. The fuse
    element is a lumped thermal mass heated by I^2 R and losing heat to
    ambient through a thermal resistance; it melts at its melt temperature
    and stays open. The melt instant inside an interval is solved exactly
    and the element cools for the rest of it with no current.
    """
    (v, gain, rail, Rf, Rth, Cth, melt, amb, Rl, dt, theta, blown) = _symbols(
        "probe_voltage", "gain", "rail_voltage", "fuse_resistance", "fuse_thermal_resistance",
        "fuse_heat_capacity", "fuse_melt_temperature", "ambient_temperature", "load_resistance",
        "dt", "fuse_temperature", "fuse_blown")
    v_amp = sp.Min(sp.Max(gain*v, -rail), rail)
    i_on = v_amp/(Rf + Rl)
    tau = Rth*Cth
    heat_to = amb + i_on**2*Rf*Rth                      # where the element is heading while it conducts
    tiny = sp.Float("1e-300")
    t_melt = tau*(sp.log(sp.Max(sp.Abs(theta - heat_to), tiny)) - sp.log(sp.Max(sp.Abs(melt - heat_to), tiny)))
    conducting = heat_to + (theta - heat_to)*sp.exp(-dt/tau)
    cooling = amb + (theta - amb)*sp.exp(-dt/tau)
    after_melt = amb + (melt - amb)*sp.exp(-(dt - sp.Min(sp.Max(t_melt, 0), dt))/tau)
    # melts in this interval: still whole, heading past the melt point, and gets there within dt.
    # A product of 0/1 indicators, not nested conditions: SymPy folds nested Piecewise
    # conditions into And, which the importer lowers to a scalar branch (refused batched).
    whole = sp.Piecewise((1, sp.Eq(blown, 0)), (0, True))
    heading_past = sp.Piecewise((1, heat_to > melt), (0, True))
    in_time = sp.Piecewise((1, t_melt < dt), (0, True))
    melts = whole*heading_past*in_time
    # blown and melts are exactly 0 or 1 and every branch is finite, so the
    # branch is selected by multiplying with them (a condition on them would
    # again be folded into And).
    theta_next = blown*cooling + (1 - blown)*(melts*after_melt + (1 - melts)*conducting)
    blown_next = blown + (1 - blown)*melts
    i_end = (1 - blown_next)*i_on
    return (
        sp.Eq(sp.Symbol("load_current", real=True), i_end, evaluate=False),
        sp.Eq(sp.Symbol("load_voltage", real=True), i_end*Rl, evaluate=False),
        sp.Eq(sp.Symbol("fuse_temperature_next", real=True), theta_next, evaluate=False),
        sp.Eq(sp.Symbol("fuse_blown_next", real=True), blown_next, evaluate=False),
    )


# Fuse constants are AUTHORED, not from a datasheet: a small fast glass fuse
# with a tin element (melts at 505 K), 0.1 ohm cold, sized so a steady 1.5 A
# melts it and with a 9.4 ms thermal time constant.
_FUSE_R = 0.1
_MELT_K = 505.08
_AMBIENT_K = 293.15
_R_TH = (_MELT_K - _AMBIENT_K)/(1.5**2*_FUSE_R)
_C_TH = 0.0094/_R_TH

PROTECTOR = InsertBoard(
    key="protector", label="protector (gain + fuse)",
    signal_input="probe_voltage", signal_outputs=("load_current", "load_voltage"),
    state={"fuse_temperature": "fuse_temperature_next", "fuse_blown": "fuse_blown_next"},
    parameters={"gain": 3.0, "rail_voltage": 12.0, "fuse_resistance": _FUSE_R,
                "fuse_thermal_resistance": _R_TH, "fuse_heat_capacity": _C_TH,
                "fuse_melt_temperature": _MELT_K, "ambient_temperature": _AMBIENT_K,
                "fuse_temperature": _AMBIENT_K, "fuse_blown": 0.0},
    equations=protector_equations,
    note="the default insert: nothing reaches a device unprotected unless the jack is switched",
)

INSERTS: dict[str, InsertBoard | None] = {
    PROTECTOR.key: PROTECTOR,
    PASS_THROUGH: None,                   # the jack's normal contact: no board, no law
}


# ---------------------------------------------------------------- the jack
def build_signal_jack(identity: str, position, *, device_part: str, device_input: str,
                      load_resistance_ohm: float, insert: str = PROTECTOR.key,
                      parameters: dict | None = None):
    """A normalled insert jack on a device's front panel, and its path to the device.

    Returns (jack part, signal path line). `device_part` is the part the
    signal feeds and `device_input` the column it takes there (e.g. the
    CRT yoke's `v_current`); `load_resistance_ohm` is that input's own
    load, which the insert board drives.
    """
    from machines import MachineLine, MachinePart
    from assembly_ports import PartPort
    import numpy as np

    if insert not in INSERTS:
        raise KeyError(f"unknown insert {insert!r}; known: {sorted(INSERTS)}")
    p = tuple(float(x) for x in position)
    contacts = (("tip", "probe signal in"), ("sleeve", "signal ground"),
                ("send", "insert send"), ("return", "insert return"))
    ports = [PartPort(f"{identity}.{name}", identity, "signal-contact",
                      np.asarray((p[0] + 0.001*k, p[1], p[2])), np.asarray((0.0, 0.0, 1.0)),
                      0.0002, False, fluid="signal", role=role)
             for k, (name, role) in enumerate(contacts)]
    board = INSERTS[insert]
    settings = dict(board.parameters) if board is not None else {}
    settings.update(parameters or {})
    settings["load_resistance"] = float(load_resistance_ohm)
    jack = MachinePart(identity, "signal-jack", p, (0.006, 0.006, 0.010), mass_kg=0.008,
                       material="unresolved-polymer", ports=ports, part_role="signal-jack",
                       attributes={"switch_normal_contacts": True,
                                   "signal_insert": {"selected": insert, "available": sorted(INSERTS),
                                                     "parameters": settings},
                                   "signal_runtime": "nodus-canvas"})
    line = MachineLine(f"{identity}.path", identity, device_part, SIGNAL_PATH, 0.002,
                       f"signal.{identity}", "copper",
                       {"transport_domain": "signal-electrical", "beam_solvable": False,
                        "load_bearing": False, "routed": True,
                        "device_input": device_input,
                        "rf_transfer_function": None if board is None else {"law": board.key},
                        "insert_selected": insert})
    return jack, line


def switch_insert(machine, jack_identity: str, insert: str, parameters: dict | None = None) -> None:
    """Change what is in a jack's insert (a declared topology change, not a flag)."""
    if insert not in INSERTS:
        raise KeyError(f"unknown insert {insert!r}")
    jack = next(p for p in machine.parts if p.identity == jack_identity)
    line = next(l for l in machine.lines if l.a == jack_identity and l.constraint == SIGNAL_PATH)
    board = INSERTS[insert]
    settings = dict(board.parameters) if board is not None else {}
    settings["load_resistance"] = jack.attributes["signal_insert"]["parameters"]["load_resistance"]
    settings.update(parameters or {})
    jack.attributes["signal_insert"] = {"selected": insert, "available": sorted(INSERTS), "parameters": settings}
    line.attributes["insert_selected"] = insert
    line.attributes["rf_transfer_function"] = None if board is None else {"law": board.key}


def signal_jacks(graph: dict) -> list[dict]:
    """The declared jacks of a machine graph and what each one's insert holds:
    the declaration a canvas is generated from."""
    nodes = {n["identity"]: n for n in graph.get("nodes", ())}
    out = []
    for edge in graph.get("edges", ()):
        if edge.get("constraint") != SIGNAL_PATH:
            continue
        jack = nodes[edge["a"]]
        selected = jack["signal_insert"]["selected"]
        out.append({"jack": jack["identity"], "device_part": edge["b"],
                    "device_input": edge["device_input"], "insert": selected,
                    "board": INSERTS[selected], "parameters": dict(jack["signal_insert"]["parameters"])})
    return out
