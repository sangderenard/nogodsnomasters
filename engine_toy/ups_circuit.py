"""PROTOTYPE: the UPS's circuits as steady-state networks, and its chips' step, ahead of their Nodus rows.

This file is a prototype, written so the UPS's boards (pcb_ups) have a circuit to describe and a step to check
against. Nothing here is Nodus content: each piece is the reference a Nodus row is to be built from and checked
against, and is replaced by that row.

The linear chip: a steady-state solver for simple circuits
----------------------------------------------------------
No transients. A network is solved for its steady state at one frequency (phasors at the line frequency for the
AC side, omega = 0 for the DC side) by modified nodal analysis, and the machine's state (battery charge, relay
positions, the MCU's mode) is propagated from step to step by the chips around it. A capacitor is an admittance,
an inductor an impedance, a relay a switch (on: R_ON, off: R_OFF), a transformer an ideal ratio, a source a
source. A constant-power load (an SMPS, the inverter's draw on its DC bus) is iterated to its operating point,
warm-started from the last step's.

  Network   the structure: named nodes ("0" is ground) and elements, each element's value a column (a batch of
            values, one a UPS): the structure is fixed, only the columns change, as a compiled row's would.
  stamp     assembles the batch of MNA matrices from the value columns (the sparse assembly a row does from its
            columns), written as the real system twice the size (complex a+jb as [[a, -b], [b, a]]), the way
            ground_law writes its network.
  solve     one AbstractTensor linalg.solve over the whole batch: every UPS in the rack in one solve.

Elements (kind, terminals, value column):
  R a b      ohms          L a b   henries        C a b   farads        Z a b   complex ohms
  S a b      closed (0/1)  V a b   volts (a +)    I a b   amps, a -> b through the element (out of a, into b)
  T a b c d  ratio n = V(c,d) / V(a,b), an ideal transformer (a, c the dotted ends)

The UPS: its power path (input relay, EMI filter, AVR autotransformer and taps, transfer relay, inverter and its
output winding, the load) on the AC side, its battery string, leads, inverter draw and charger on the DC side.
`step` is one step of every chip on its boards: the MCU, the charger, the battery, the display adapter.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

import segment_display as seg
import ups_parts

R_ON, R_OFF = 0.005, 1.0e9           # a closed relay contact, an open one (its insulation)
LINE_HZ = 60.0
ITERATIONS = 3                       # constant-power iterations a step (warm-started)


def _at():
    from src.common.tensors.abstraction import AbstractTensor
    from src.common.tensors.numpy_backend import NumPyTensorOperations  # noqa: F401  (registers the backend)
    from src.common.tensors import linalg
    return AbstractTensor, linalg


@dataclass
class Network:
    nodes: list = field(default_factory=lambda: ["0"])
    elements: list = field(default_factory=list)       # (kind, name, terminals)

    def node(self, name):
        if name not in self.nodes:
            self.nodes.append(name)
        return self.nodes.index(name)

    def add(self, kind, name, *terminals):
        for t in terminals:
            self.node(t)
        self.elements.append((kind, name, terminals))
        return self

    def extras(self):
        """the extra unknowns: one current per voltage source and per transformer, in element order."""
        return [e[1] for e in self.elements if e[0] in ("V", "T")]

    def size(self):
        return len(self.nodes) - 1 + len(self.extras())

    def stamp(self, values: dict, omega: float):
        """the batch of real MNA systems [2N x 2N], [2N] from the value columns (each (B,), complex where it is)."""
        batch = len(next(iter(values.values())))
        n = self.size()
        A = np.zeros((batch, n, n), complex)
        b = np.zeros((batch, n), complex)
        idx = lambda t: self.nodes.index(t) - 1                  # noqa: E731  ground is -1, dropped
        extra = {name: len(self.nodes) - 1 + k for k, name in enumerate(self.extras())}

        def admit(a, c, y):
            ia, ic = idx(a), idx(c)
            if ia >= 0:
                A[:, ia, ia] += y
            if ic >= 0:
                A[:, ic, ic] += y
            if ia >= 0 and ic >= 0:
                A[:, ia, ic] -= y
                A[:, ic, ia] -= y
        for kind, name, t in self.elements:
            v = np.asarray(values[name], complex)
            if kind == "R":
                admit(t[0], t[1], 1.0 / v)
            elif kind == "Z":
                admit(t[0], t[1], 1.0 / v)
            elif kind == "L":
                admit(t[0], t[1], 1.0 / (1j * omega * v) if omega > 0 else 1.0 / R_ON)
            elif kind == "C":
                admit(t[0], t[1], 1j * omega * v if omega > 0 else 1.0 / R_OFF)
            elif kind == "S":
                admit(t[0], t[1], v / R_ON + (1.0 - v) / R_OFF)
            elif kind == "I":
                ia, ic = idx(t[0]), idx(t[1])
                if ia >= 0:
                    b[:, ia] -= v
                if ic >= 0:
                    b[:, ic] += v
            elif kind == "V":
                k, ia, ic = extra[name], idx(t[0]), idx(t[1])
                for i, s in ((ia, 1.0), (ic, -1.0)):
                    if i >= 0:
                        A[:, i, k] += s
                        A[:, k, i] += s
                b[:, k] = v
            elif kind == "T":
                k = extra[name]
                ia, ib, ic, id_ = (idx(x) for x in t)
                # the primary current ip (into a, out of b) is the unknown; the secondary's is -ip / n (into c)
                for i, s in ((ia, 1.0), (ib, -1.0)):
                    if i >= 0:
                        A[:, i, k] += s
                for i, s in ((ic, -1.0), (id_, 1.0)):
                    if i >= 0:
                        A[:, i, k] += s / v
                # the ratio: V(c) - V(d) - n (V(a) - V(b)) = 0
                for i, s in ((ic, 1.0), (id_, -1.0)):
                    if i >= 0:
                        A[:, k, i] += s
                for i, s in ((ia, -1.0), (ib, 1.0)):
                    if i >= 0:
                        A[:, k, i] += s * v
            else:
                raise ValueError(f"unknown element kind {kind!r}")
        real_A = np.block([[A.real, -A.imag], [A.imag, A.real]])
        real_b = np.concatenate([b.real, b.imag], axis=1)
        return real_A, real_b

    def solve(self, values: dict, omega: float):
        """node voltages {name: (B,) complex} and extra currents {name: (B,) complex}: one batched solve."""
        AT, linalg = _at()
        real_A, real_b = self.stamp(values, omega)
        x = linalg.solve(AT.get_tensor(real_A), AT.get_tensor(real_b))
        x = np.asarray(x.data if hasattr(x, "data") else x, float)
        n = self.size()
        z = x[:, :n] + 1j * x[:, n:]
        volts = {"0": np.zeros(z.shape[0], complex)}
        for k, name in enumerate(self.nodes[1:]):
            volts[name] = z[:, k]
        currents = {name: z[:, len(self.nodes) - 1 + k] for k, name in enumerate(self.extras())}
        return volts, currents


# ---------------------------------------------------------------------------------------------------- the UPS

def ac_network() -> Network:
    """the power path: line, input relay, EMI filter, AVR autotransformer, transfer relay, inverter, load."""
    n = Network()
    n.add("V", "line", "line", "0")                 # the wall
    n.add("R", "line_r", "line", "inlet")           # the building's wiring and the cord
    n.add("S", "k_input", "inlet", "k1")            # the input relay (conditioner board)
    n.add("L", "emi_l", "k1", "filt")               # the EMI choke
    n.add("C", "emi_c", "filt", "0")                # its X capacitor
    n.add("Z", "rectifier", "filt", "0")            # the charger's (standby) or PFC's (online) draw, iterated
    n.add("T", "avr", "filt", "0", "avr", "0")      # the AVR autotransformer, tap ratio
    n.add("S", "k_line", "avr", "out")              # the transfer relay, line side
    n.add("V", "inverter", "inv_src", "0")          # the inverter's bridge (inverter board)
    n.add("R", "inv_r", "inv_src", "inv")           # its output winding
    n.add("S", "k_inverter", "inv", "out")          # the transfer relay, inverter side
    n.add("Z", "load", "out", "0")                  # the load on the backed outlets, iterated
    return n


def dc_network() -> Network:
    """the battery side: the string's open-circuit voltage, its resistance, the leads, the inverter, the charger."""
    n = Network()
    n.add("V", "ocv", "cells", "0")
    n.add("R", "pack_r", "cells", "terminal")
    n.add("R", "leads_r", "terminal", "bus")        # the AWG 8 leads, the fuse
    n.add("I", "inverter_draw", "bus", "0")         # the inverter's draw on its DC bus, iterated
    n.add("I", "charger", "0", "bus")               # the charger's current into the string
    return n


#: a 12 V VRLA block's and an LFP cell's open-circuit voltage against state of charge (rest), and their charge
#: limits: VRLA 2.40 V a cell absorption, LFP 3.55 V; and the cutoffs the MCU shuts the inverter down at
OCV = {"agm": ((0.0, 0.1, 0.5, 0.9, 1.0), (11.6, 11.75, 12.2, 12.65, 12.85), 12.0, 14.4, 10.5),
       "lifepo4": ((0.0, 0.05, 0.2, 0.8, 0.95, 1.0), (2.8, 3.0, 3.22, 3.30, 3.35, 3.45), 3.2, 3.55, 2.9)}
#: AVR: boost under 108 V, buck over 130 V (the 120 V range), 3 V hysteresis; the transfer window 90-140 V
AVR_BOOST, AVR_BUCK, AVR_HYST = 108.0, 130.0, 3.0
TAP = {"boost": 1.15, "normal": 1.0, "buck": 0.87}
TRANSFER = (90.0, 140.0)
LOAD_PF = 0.95                       # an SMPS with PFC


#: a unit's internal resistance (a 9 Ah VRLA block, a 32700 LFP cell), ohms
UNIT_R = {"agm": 0.018, "lifepo4": 0.006}
#: Peukert's exponent: a lead-acid block gives far less than its 20-hour capacity at a UPS's rate; LFP nearly all
PEUKERT = {"agm": 1.15, "lifepo4": 1.03}


@dataclass
class Batch:
    """one value per UPS for every column the chips and the networks read: the batch a row would carry."""
    models: list

    def __post_init__(self):
        self.specs = [ups_parts.MODELS[m] for m in self.models]
        self.B = len(self.models)
        rate = [ups_parts.ratings(m, 0.0) for m in self.models]
        chem = [sp["chemistry"] for sp in self.specs]
        series = [sp["bus_v"] / OCV[c][2] for sp, c in zip(self.specs, chem)]
        parallel = [sp["pack"].get("parallel", 1) for sp in self.specs]
        self.chemistry = chem
        self.series = np.array(series)
        self.ah = np.array([r["pack_ah"] for r in rate])
        self.usable_wh = np.array([r["usable_wh"] for r in rate])
        self.pack_r = np.array([UNIT_R[c] * n / p for c, n, p in zip(chem, series, parallel)])
        self.charge_cc = np.array([ups_parts.CHARGE_C[c] for c in chem]) * self.ah
        self.charge_cv = np.array([OCV[c][3] for c in chem]) * self.series
        self.cutoff = np.array([OCV[c][4] for c in chem]) * self.series
        self.efficiency = np.array([sp["efficiency"] for sp in self.specs])
        self.watts = np.array([sp["watts"] for sp in self.specs], float)
        self.bus_v = np.array([sp["bus_v"] for sp in self.specs], float)
        self.peukert = np.array([PEUKERT[c] for c in chem])

    def ocv(self, soc):
        return np.array([np.interp(soc[k], OCV[c][0], OCV[c][1]) for k, c in enumerate(self.chemistry)]) * self.series


def initial_state(batch: Batch, soc=1.0):
    B = batch.B
    return {"soc": np.full(B, soc), "tap": np.zeros(B), "on_battery": np.zeros(B), "shutdown": np.zeros(B),
            "load_z": np.full(B, 1.0e3 + 0j), "rect_z": np.full(B, 1.0e4 + 0j), "inv_draw": np.zeros(B),
            "bus_v": batch.bus_v.copy()}


def step(batch: Batch, state: dict, inputs: dict, dt: float):
    """one step of the UPS's chips and its two networks. inputs: line_v (B,), load_w (B,), mode (0 online,
    1 standby) (B,), avr (0/1) (B,), test (0/1) (B,). Returns the new state and the stats (B,) of each."""
    B = batch.B
    line_v = np.asarray(inputs["line_v"], float)
    load_w = np.asarray(inputs["load_w"], float)
    standby = np.asarray(inputs["mode"], float)
    avr_on = np.asarray(inputs["avr"], float)
    test = np.asarray(inputs.get("test", np.zeros(B)), float)
    s = dict(state)

    # ---- the MCU (control board): line window, AVR taps with hysteresis, transfer, low-battery shutdown
    line_ok = (line_v > TRANSFER[0]) & (line_v < TRANSFER[1]) & (test < 0.5)
    tap = s["tap"].copy()                           # -1 buck, 0 normal, +1 boost
    tap = np.where(avr_on < 0.5, 0.0, tap)
    tap = np.where((avr_on > 0.5) & (line_v < AVR_BOOST), 1.0, tap)
    tap = np.where((avr_on > 0.5) & (line_v > AVR_BUCK), -1.0, tap)
    tap = np.where((tap > 0) & (line_v > AVR_BOOST + AVR_HYST), 0.0, tap)
    tap = np.where((tap < 0) & (line_v < AVR_BUCK - AVR_HYST), 0.0, tap)
    on_battery = (~line_ok).astype(float)
    cut = batch.cutoff
    empty = (s["bus_v"] < cut) | (s["soc"] < 0.01)
    shutdown = np.where(line_ok, 0.0, np.maximum(s["shutdown"], empty.astype(float)))
    online = (standby < 0.5)
    inverter_feeds = np.where(online, 1.0, on_battery) * (1.0 - shutdown)
    ratio = np.where(tap > 0, TAP["boost"], np.where(tap < 0, TAP["buck"], TAP["normal"]))

    # ---- the charger (charger board): constant current to its limit, then constant voltage
    chem_cv, i_cc, pack_r = batch.charge_cv, batch.charge_cc, batch.pack_r
    ocv = batch.ocv(s["soc"])
    charge_a = np.where(line_ok, np.clip((chem_cv - ocv) / pack_r, 0.0, i_cc), 0.0)
    charge_w = charge_a * chem_cv
    eff = batch.efficiency

    # ---- the AC network: the operating point of the constant-power loads, warm-started
    load_z, rect_z, inv_draw, bus_v = s["load_z"], s["rect_z"], s["inv_draw"], s["bus_v"]
    ac, dc = ac_network(), dc_network()
    nominal = 120.0
    for _ in range(ITERATIONS):
        values = {
            "line": line_v * line_ok + 0j, "line_r": np.full(B, 0.15), "k_input": line_ok.astype(float),
            "emi_l": np.full(B, 1.0e-3), "emi_c": np.full(B, 0.47e-6), "rectifier": rect_z,
            "avr": ratio, "k_line": (1.0 - inverter_feeds) * line_ok,
            "inverter": nominal * inverter_feeds + 0j, "inv_r": np.full(B, 0.25),
            "k_inverter": inverter_feeds, "load": load_z}
        volts, currents = ac.solve(values, 2 * math.pi * LINE_HZ)
        v_out = np.abs(volts["out"])
        s_load = load_w / LOAD_PF * (LOAD_PF + 1j * math.sin(math.acos(LOAD_PF)))
        load_z = np.where(v_out > 1.0, v_out ** 2 / np.conj(s_load + 1e-9), load_z)
        inv_w = np.where(inverter_feeds > 0.5, load_w + 0.0, 0.0)
        # the line's draw: the charger, and in online mode the PFC that feeds the inverter's bus
        rect_w = charge_w / 0.88 + np.where(online & line_ok, inv_w / eff, 0.0) + 15.0
        v_f = np.maximum(np.abs(volts["filt"]), 1.0)
        rect_z = np.where(line_ok, v_f ** 2 / rect_w + 0j, 1.0e6 + 0j)
        # the DC network: the battery carries what the line does not
        draw = np.where(on_battery > 0.5, inv_w / eff, 0.0)
        inv_draw = draw / np.maximum(bus_v, 1.0)
        dvolts, _ = dc.solve({"ocv": ocv + 0j, "pack_r": pack_r, "leads_r": np.full(B, 0.004),
                              "inverter_draw": inv_draw + 0j, "charger": charge_a + 0j}, 0.0)
        bus_v = np.real(dvolts["bus"])
    battery_a = np.real((dvolts["cells"] - dvolts["terminal"]) / pack_r)   # + discharging

    # ---- the battery: its charge, from its current
    # discharging at I draws I (I / I_20)^(k - 1) from the 20-hour capacity (Peukert); charging puts back 95 %
    i20 = batch.ah / 20.0
    drawn = np.where(battery_a > 0, battery_a * np.maximum(battery_a / i20, 1.0) ** (batch.peukert - 1.0),
                     0.95 * battery_a)
    soc = np.clip(s["soc"] - drawn * dt / (batch.ah * 3600.0), 0.0, 1.0)

    # ---- the stats the MCU reports, and the display adapter's segments
    usable_wh = batch.usable_wh
    runtime_min = np.where(load_w > 1.0, usable_wh * soc * eff / np.maximum(load_w, 1.0) * 60.0, 999.0)
    stats = {"in_v": line_v * line_ok, "out_v": v_out, "hz": np.where(v_out > 1, LINE_HZ, 0.0),
             "load_pct": 100.0 * load_w / batch.watts, "batt_pct": 100.0 * soc,
             "runtime_min": runtime_min, "battery_a": battery_a, "bus_v": bus_v,
             "line_a": np.abs(currents["line"]), "charge_a": charge_a, "on_battery": on_battery,
             "tap": tap, "shutdown": shutdown}
    s.update(soc=soc, tap=tap, on_battery=on_battery, shutdown=shutdown, load_z=load_z, rect_z=rect_z,
             inv_draw=inv_draw, bus_v=bus_v)
    return s, stats


#: the readouts the display adapter drives, and how each formats its stat (as the front panel lays them out)
READOUTS = (("in_v", "{:3.0f}"), ("out_v", "{:3.0f}"), ("hz", "{:2.0f}"), ("load_pct", "{:3.0f}"),
            ("batt_pct", "{:3.0f}"), ("runtime_min", "{:3.0f}"))


def display_adapter(stats: dict, k: int) -> dict:
    """PROTOTYPE of the display adapter row: one UPS's stats to each readout's segment masks (bit 0 = a ... 6 = g)."""
    out = {}
    order = "abcdefg"
    for name, fmt in READOUTS:
        text = fmt.format(min(float(stats[name][k]), 999.0))
        masks = []
        for ch in text:
            lit = seg.GLYPHS.get(ch, "")
            masks.append(sum(1 << order.index(c) for c in lit))
        out[name] = masks
    return out
