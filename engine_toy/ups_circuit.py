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

The UPS: its two networks are read off its mesh's components (ups_schematic: K1, L1, CX1, T1, K4, Q1-Q8, T2,
BT1, U1 ...), each a stamp named by its reference. `Bank` steps UPSes of one model together; `step` is one step
of every chip on the boards (the MCU, the charger, the battery) and `display_adapter` the readouts' feed.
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
#
# The networks are read off the UPS's mesh: every solver component (ups_schematic) a stamp of its kind, named by
# its reference, so a value column is a component's (K1 closed, T1's tap, Q1-Q8's duty ...). What is not on the
# UPS's boards is named as such: the wall and its wiring ("line", "wiring"), the neutral-earth bond at the panel
# ("bond"), the loads on the outlets ("load", "pass_load").

NOMINAL_V = 120.0
#: the line window the MCU transfers outside of, and the AVR's thresholds (the 120 V range), 3 V hysteresis
TRANSFER = (90.0, 140.0)
AVR_BOOST, AVR_BUCK, AVR_HYST = 108.0, 130.0, 3.0
LOAD_PF = 0.95                       # an SMPS with PFC
#: a breaker or fuse opens past this many times its rating (steady state: an overload, not a fault's curve)
TRIP_FACTOR = 1.35


def networks(components):
    """(ac, dc) Networks from a UPS's components, and how each component's value column is named."""
    ac, dc = Network(), Network()
    ac.add("V", "line", "line", "0")
    ac.add("R", "wiring", "line", "line_w")
    ac.add("R", "bond", "pe", "0")
    ac.add("Z", "load", "out", "0")
    for c in components:
        n = c.nodes
        if c.kind == "F":
            ac.add("S", c.ref, "line_w", n[1])
        elif c.kind == "K" and len(n) == 2:
            ac.add("S", c.ref, *n)
        elif c.kind == "K" and len(n) == 3:              # a changeover: common, line side, inverter side
            ac.add("S", f"{c.ref}.line", n[0], n[1])
            ac.add("S", f"{c.ref}.inverter", n[2], n[1])
        elif c.kind in ("R", "L", "C") and c.side == "ac":
            ac.add(c.kind, c.ref, *n)
        elif c.kind in ("R", "C") and c.side == "dc":
            dc.add(c.kind, c.ref, *n)
        elif c.kind == "MOV":
            ac.add("R", c.ref, *n)
        elif c.kind == "T":
            ac.add("T", c.ref, *n)
        elif c.kind == "BRIDGE":
            bus, ret, pri, pri_n = n
            ac.add("V", c.ref, f"{pri}_src", pri_n)       # the averaged bridge: duty times the bus
            ac.add("R", f"{c.ref}.rds", f"{pri}_src", pri)
            ac.add("R", f"{c.ref}.float", pri_n, "0")     # the primary floats: its only tie is its insulation
            dc.add("I", f"{c.ref}.draw", bus, ret)
        elif c.kind == "CHARGER":
            a, b, bus, ret = n
            ac.add("Z", f"{c.ref}.in", a, b)
            dc.add("I", f"{c.ref}.out", ret, bus)
        elif c.kind == "BATTERY":
            cells, ret = n
            dc.add("V", f"{c.ref}.ocv", f"{cells}_int", ret)
            dc.add("R", f"{c.ref}.r", f"{cells}_int", cells)
    ac.add("Z", "pass_load", "inlet", "0")
    return ac, dc


#: a 12 V VRLA block's and an LFP cell's open-circuit voltage against state of charge (rest), unit volts, the
#: charge limit (VRLA 2.40 V a cell absorption, LFP 3.55 V) and the cutoff the MCU shuts the inverter down at
OCV = {"agm": ((0.0, 0.1, 0.5, 0.9, 1.0), (11.6, 11.75, 12.2, 12.65, 12.85), 12.0, 14.4, 10.5),
       "lifepo4": ((0.0, 0.05, 0.2, 0.8, 0.95, 1.0), (2.8, 3.0, 3.22, 3.30, 3.35, 3.45), 3.2, 3.55, 2.9)}
#: a unit's internal resistance (a 9 Ah VRLA block, a 32700 LFP cell), ohms; Peukert's exponent
UNIT_R = {"agm": 0.018, "lifepo4": 0.006}
PEUKERT = {"agm": 1.15, "lifepo4": 1.03}


class Bank:
    """UPSes of one model, stepped together: one value a UPS in every column, one solve for all of them."""

    def __init__(self, meshes):
        import ups_schematic
        models = {m.attributes["ups"]["model"] for m in meshes}
        if len(models) != 1:
            raise ValueError(f"a bank is one model (one network): {sorted(models)}")
        self.model = models.pop()
        self.meshes = list(meshes)
        self.B = len(meshes)
        spec = ups_parts.MODELS[self.model]
        self.spec = spec
        self.components = ups_schematic.components_of(meshes[0])
        self.ref = {c.ref: c for c in self.components}
        self.ac, self.dc = networks(self.components)
        self.readouts = readouts_of(meshes[0])
        chem = spec["chemistry"]
        rate = ups_parts.ratings(self.model, 0.0)
        self.chemistry = chem
        self.series = spec["bus_v"] / OCV[chem][2]
        parallel = spec["pack"].get("parallel", 1)
        self.ah = rate["pack_ah"]
        self.usable_wh = rate["usable_wh"]
        self.pack_r = UNIT_R[chem] * self.series / parallel
        self.charge_cc = ups_parts.CHARGE_C[chem] * self.ah
        self.charge_cv = OCV[chem][3] * self.series
        self.cutoff = OCV[chem][4] * self.series
        self.efficiency = spec["efficiency"]
        self.watts = float(spec["watts"])
        self.bus_v = float(spec["bus_v"])
        self.peukert = PEUKERT[chem]
        self.rating_a = float(spec["protection"][1])

    def ocv(self, soc):
        xs, ys = OCV[self.chemistry][0], OCV[self.chemistry][1]
        return np.interp(soc, xs, ys) * self.series

    def state(self, soc=1.0):
        B = self.B
        return {"soc": np.full(B, soc), "tap": np.zeros(B), "shutdown": np.zeros(B), "tripped": np.zeros(B),
                "load_z": np.full(B, 1.0e3 + 0j), "pass_z": np.full(B, 1.0e6 + 0j), "rect_z": np.full(B, 1.0e4 + 0j),
                "bus_v": np.full(B, self.bus_v), "duty": np.full(B, 0.9)}


def readouts_of(mesh):
    """the front panel's readouts as the mesh lays them out: [(column, digits, format)], in the panel's order."""
    seen = {}
    for p in mesh.parts:
        s = (p.attributes or {}).get("seven_segment")
        if s and s["column"] not in seen:
            seen[s["column"]] = (s["column"], s["digits"], s["format"])
    return list(seen.values())


def step(bank: Bank, state: dict, inputs: dict, dt: float):
    """one step of a bank's chips and its two networks. inputs (each (B,)): line_v, load_w, pass_w (on the
    surge-only outlets), mode (0 ONLINE, 1 STANDBY), avr (0/1), test (0/1). The new state, and every column the
    MCU reports (the readouts' columns among them)."""
    B = bank.B
    z = np.zeros(B)
    line_v = np.asarray(inputs["line_v"], float)
    load_w = np.asarray(inputs["load_w"], float)
    pass_w = np.asarray(inputs.get("pass_w", z), float)
    standby = np.asarray(inputs["mode"], float)
    avr_on = np.asarray(inputs["avr"], float)
    test = np.asarray(inputs.get("test", z), float)
    s = dict(state)
    tripped = s["tripped"]

    # ---- U2, the MCU: the line window, the AVR taps with hysteresis, the transfer, low-battery shutdown
    line_ok = (line_v > TRANSFER[0]) & (line_v < TRANSFER[1]) & (test < 0.5) & (tripped < 0.5)
    tap = np.where(avr_on < 0.5, 0.0, s["tap"])
    tap = np.where((avr_on > 0.5) & (line_v < AVR_BOOST), 1.0, tap)
    tap = np.where((avr_on > 0.5) & (line_v > AVR_BUCK), -1.0, tap)
    tap = np.where((tap > 0) & (line_v > AVR_BOOST + AVR_HYST), 0.0, tap)
    tap = np.where((tap < 0) & (line_v < AVR_BUCK - AVR_HYST), 0.0, tap)
    empty = (s["bus_v"] < bank.cutoff) | (s["soc"] < 0.01)
    shutdown = np.where(line_ok, 0.0, np.maximum(s["shutdown"], empty.astype(float)))
    online = standby < 0.5
    inverter_feeds = np.where(online, 1.0, (~line_ok).astype(float)) * (1.0 - shutdown)
    relays = {"K1": line_ok.astype(float), "K4": (1.0 - inverter_feeds) * line_ok,
              "K2": (tap > 0).astype(float), "K3": (tap < 0).astype(float), "K5": line_ok.astype(float)}
    ratios = bank.ref["T1"].value
    ratio = np.where(tap > 0, ratios["boost"], np.where(tap < 0, ratios["buck"], ratios["through"]))

    # ---- U1, the charger (averaged): constant current to its limit, then constant voltage
    ocv = bank.ocv(s["soc"])
    charge_a = np.where(line_ok, np.clip((bank.charge_cv - ocv) / bank.pack_r, 0.0, bank.charge_cc), 0.0)
    charge_w = charge_a * bank.charge_cv

    # ---- the networks: the constant-power loads' operating point, warm-started from the last step
    load_z, pass_z, rect_z, bus_v, duty = s["load_z"], s["pass_z"], s["rect_z"], s["bus_v"], s["duty"]
    bridge = next(c for c in bank.components if c.kind == "BRIDGE")
    eff = bank.efficiency
    for _ in range(ITERATIONS):
        values = {"line": line_v * (tripped < 0.5) + 0j, "wiring": np.full(B, 0.15), "bond": np.full(B, 0.5),
                  "load": load_z, "pass_load": pass_z, "U1.in": rect_z,
                  f"{bridge.ref}": duty * bus_v / math.sqrt(2.0) * inverter_feeds + 0j,
                  f"{bridge.ref}.rds": np.full(B, bridge.value), f"{bridge.ref}.float": np.full(B, R_OFF),
                  "T1": ratio}
        for c in bank.components:
            if c.kind == "F":
                values[c.ref] = 1.0 - tripped
            elif c.kind == "K" and len(c.nodes) == 2:
                values[c.ref] = relays.get(c.ref, np.ones(B))
            elif c.kind == "K" and len(c.nodes) == 3:
                values[f"{c.ref}.line"] = relays[c.ref]
                values[f"{c.ref}.inverter"] = inverter_feeds
            elif c.kind in ("R", "L", "C") and c.side == "ac":
                values[c.ref] = np.full(B, c.value)
            elif c.kind == "MOV":
                values[c.ref] = np.full(B, R_OFF)
            elif c.kind == "T" and c.ref != "T1":
                values[c.ref] = np.full(B, c.value)
        volts, currents = bank.ac.solve(values, 2 * math.pi * LINE_HZ)
        v_out = np.abs(volts["out"])
        # the bridge regulates its output: its duty follows the output's error, up to 0.95
        duty = np.clip(duty * np.where((inverter_feeds > 0.5) & (v_out > 1.0), NOMINAL_V / np.maximum(v_out, 1.0),
                                       1.0), 0.05, 0.95)
        sin = math.sin(math.acos(LOAD_PF))
        s_load = load_w / LOAD_PF * (LOAD_PF + 1j * sin)
        load_z = np.where(v_out > 1.0, v_out ** 2 / np.conj(s_load + 1e-9), load_z)
        v_in = np.abs(volts["inlet"])
        pass_z = np.where((v_in > 1.0) & (pass_w > 0.5), v_in ** 2 / (pass_w + 0j), 1.0e6 + 0j)
        # what the bridge delivers: its source's volts times its current (the load, the winding, its own loss)
        bridge_w = np.abs(currents[bridge.ref]) * np.abs(volts[f"{bridge.nodes[2]}_src"] - volts[bridge.nodes[3]])
        dc_draw_w = np.where(inverter_feeds > 0.5, bridge_w / eff, 0.0)
        # the line carries the charger, and in ONLINE the PFC feeding the bus; the battery what the line does not
        rect_w = charge_w / 0.88 + np.where(online & line_ok, dc_draw_w, 0.0) + 15.0
        v_f = np.maximum(np.abs(volts["filt"]), 1.0)
        rect_z = np.where(line_ok, v_f ** 2 / rect_w + 0j, 1.0e6 + 0j)
        draw_a = np.where(line_ok, 0.0, dc_draw_w) / np.maximum(bus_v, 1.0)
        dvalues = {"BT1.ocv": ocv + 0j, "BT1.r": np.full(B, bank.pack_r), f"{bridge.ref}.draw": draw_a + 0j,
                   "U1.out": charge_a + 0j}
        for c in bank.components:
            if c.side == "dc" and c.kind in ("R", "C"):
                dvalues[c.ref] = np.full(B, c.value)
        dvolts, _ = bank.dc.solve(dvalues, 0.0)
        bus_v = np.real(dvolts[bridge.nodes[0]])
    battery_a = np.real((dvolts["cells_int"] - dvolts["cells"]) / bank.pack_r)   # + discharging
    line_a = np.abs(currents["line"])
    tripped = np.maximum(tripped, (line_a > TRIP_FACTOR * bank.rating_a).astype(float))

    # ---- BT1: its charge from its current (Peukert discharging, 95 % back charging)
    i20 = bank.ah / 20.0
    drawn = np.where(battery_a > 0, battery_a * np.maximum(battery_a / i20, 1.0) ** (bank.peukert - 1.0),
                     0.95 * battery_a)
    soc = np.clip(s["soc"] - drawn * dt / (bank.ah * 3600.0), 0.0, 1.0)

    # ---- what the MCU reports: every readout's column, and the rest of its status
    runtime = np.where(load_w > 1.0, bank.usable_wh * soc * eff / np.maximum(load_w, 1.0) * 60.0, 999.0)
    report = {"input_v": line_v * (tripped < 0.5), "output_v": v_out, "output_hz": np.where(v_out > 1, LINE_HZ, 0.0),
              "load_percent": 100.0 * load_w / bank.watts, "battery_percent": 100.0 * soc,
              "runtime_min": runtime, "battery_a": battery_a, "bus_v": bus_v, "line_a": line_a,
              "charge_a": charge_a, "on_battery": (~line_ok).astype(float) * (1 - shutdown), "tap": tap,
              "shutdown": shutdown, "tripped": tripped, "duty": duty,
              "led_online": ((v_out > 1) & line_ok).astype(float), "led_battery": (~line_ok & (v_out > 1)).astype(float),
              "led_avr": (tap != 0).astype(float), "led_bypass": z, "led_fault": np.maximum(tripped, shutdown)}
    s.update(soc=soc, tap=tap, shutdown=shutdown, tripped=tripped, load_z=load_z, pass_z=pass_z, rect_z=rect_z,
             bus_v=bus_v, duty=duty)
    return s, report


#: every column the MCU reports (step's report): a readout on the panel must be one of these
REPORTED = ("input_v", "output_v", "output_hz", "load_percent", "battery_percent", "runtime_min", "battery_a",
            "bus_v", "line_a", "charge_a", "on_battery", "tap", "shutdown", "tripped", "duty",
            "led_online", "led_battery", "led_avr", "led_bypass", "led_fault")


def display_adapter(bank: Bank, report: dict, k: int) -> dict:
    """PROTOTYPE of U3's feed, the display adapter row: one UPS's report to each readout's segment masks
    (bit 0 = a ... 6 = g), for the readouts the mesh has, in its formats."""
    order = "abcdefg"
    out = {}
    for column, digits, fmt in bank.readouts:
        text = fmt.format(min(float(report[column][k]), 10 ** digits - 1))[-digits:].rjust(digits)
        out[column] = [sum(1 << order.index(ch) for ch in seg.GLYPHS.get(c, "")) for c in text]
    return out
