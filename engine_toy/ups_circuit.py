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

import ups_chips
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

    def stamp_into(self, values, omega, add_matrix, add_rhs, *, imaginary=1j):
        """Stamp the same circuit into a numerical batch or a symbolic law."""
        idx = lambda t: self.nodes.index(t) - 1                  # noqa: E731  ground is -1, dropped
        extra = {name: len(self.nodes) - 1 + k for k, name in enumerate(self.extras())}

        def admit(a, c, y):
            ia, ic = idx(a), idx(c)
            if ia >= 0:
                add_matrix(ia, ia, y)
            if ic >= 0:
                add_matrix(ic, ic, y)
            if ia >= 0 and ic >= 0:
                add_matrix(ia, ic, -y)
                add_matrix(ic, ia, -y)
        for kind, name, t in self.elements:
            v = values[name]
            if kind == "R":
                admit(t[0], t[1], 1.0 / v)
            elif kind == "Z":
                admit(t[0], t[1], 1.0 / v)
            elif kind == "L":
                admit(t[0], t[1], 1.0 / (imaginary * omega * v) if omega > 0 else 1.0 / R_ON)
            elif kind == "C":
                admit(t[0], t[1], imaginary * omega * v if omega > 0 else 1.0 / R_OFF)
            elif kind == "S":
                admit(t[0], t[1], v / R_ON + (1.0 - v) / R_OFF)
            elif kind == "I":
                ia, ic = idx(t[0]), idx(t[1])
                if ia >= 0:
                    add_rhs(ia, -v)
                if ic >= 0:
                    add_rhs(ic, v)
            elif kind == "V":
                k, ia, ic = extra[name], idx(t[0]), idx(t[1])
                for i, s in ((ia, 1.0), (ic, -1.0)):
                    if i >= 0:
                        add_matrix(i, k, s)
                        add_matrix(k, i, s)
                add_rhs(k, v)
            elif kind == "T":
                k = extra[name]
                ia, ib, ic, id_ = (idx(x) for x in t)
                # the primary current ip (into a, out of b) is the unknown; the secondary's is -ip / n (into c)
                for i, s in ((ia, 1.0), (ib, -1.0)):
                    if i >= 0:
                        add_matrix(i, k, s)
                for i, s in ((ic, -1.0), (id_, 1.0)):
                    if i >= 0:
                        add_matrix(i, k, s / v)
                # the ratio: V(c) - V(d) - n (V(a) - V(b)) = 0
                for i, s in ((ic, 1.0), (id_, -1.0)):
                    if i >= 0:
                        add_matrix(k, i, s)
                for i, s in ((ia, -1.0), (ib, 1.0)):
                    if i >= 0:
                        add_matrix(k, i, s * v)
            else:
                raise ValueError(f"unknown element kind {kind!r}")
    def stamp(self, values: dict, omega: float):
        """the batch of real MNA systems [2N x 2N], [2N] from the value columns."""
        import numpy as np

        batch = len(next(iter(values.values())))
        n = self.size()
        A = np.zeros((batch, n, n), complex)
        b = np.zeros((batch, n), complex)

        def matrix(row, col, value):
            A[:, row, col] += value

        def rhs(row, value):
            b[:, row] += value

        self.stamp_into({name: np.asarray(value, complex) for name, value in values.items()}, omega, matrix, rhs)
        real_A = np.block([[A.real, -A.imag], [A.imag, A.real]])
        real_b = np.concatenate([b.real, b.imag], axis=1)
        return real_A, real_b

    def solve(self, values: dict, omega: float):
        """node voltages {name: (B,) complex} and extra currents {name: (B,) complex}: one batched solve."""
        import numpy as np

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

    def solve_one(self, values, omega):
        """Scalar bench adapter for a half-cycle of one unit."""
        volts, currents = self.solve({name: [value] for name, value in values.items()}, omega)
        return ({name: complex(value[0]) for name, value in volts.items()},
                {name: complex(value[0]) for name, value in currents.items()})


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
OCV = {"agm": (*ups_chips.OCV_CURVES[0], 12.0, 14.4, 10.5),          # the battery chip's curves
       "lifepo4": (*ups_chips.OCV_CURVES[1], 3.2, 3.55, 2.9)}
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
        import numpy as np

        xs, ys = OCV[self.chemistry][0], OCV[self.chemistry][1]
        return np.interp(soc, xs, ys) * self.series



def readouts_of(mesh):
    """the front panel's readouts as the mesh lays them out: [(column, digits, format)], in the panel's order."""
    seen = {}
    for p in mesh.parts:
        s = (p.attributes or {}).get("seven_segment")
        if s and s["column"] not in seen:
            seen[s["column"]] = (s["column"], s["digits"], s["format"])
    return list(seen.values())


def _relays(relays):
    """the MCU's relay port (input, line side, inverter feeds, AVR tap) as the switches' closures."""
    k1, k4, feeds, tap = (float(v) for v in relays)
    return {"K1": k1, "K5": k1, "K2": float(tap > 0), "K3": float(tap < 0), "K4.line": k4, "K4.inverter": feeds}


def ac_path(bank: Bank, fields: dict, solve=None):
    """the conditioner's linear chip: the AC network read off the mesh's components, solved at line frequency.
    Its loads draw constant power, so their impedances are iterated to the operating point inside the chip."""
    bridge = next(c for c in bank.components if c.kind == "BRIDGE")
    ratios = bank.ref["T1"].value
    solve = solve or bank.ac.solve_one

    def run(chip, read, inputs):
        line_v = float(inputs.get("ac_path.line", 0.0))
        load_w = float(inputs.get("load_w", 0.0))
        pass_w = float(inputs.get("pass_w", 0.0))
        tripped = float(read("tripped"))
        sw = _relays(read("relays"))
        tap = float(read("relays")[3])
        ratio = ratios["boost"] if tap > 0 else ratios["buck"] if tap < 0 else ratios["through"]
        inverter_v = float(read("inverter_v"))
        bus_v = max(float(read("bus_v")), 1.0)
        feeds_line = sw["K1"] > 0.5 and sw["K4.inverter"] > 0.5        # online: the PFC feeds the bus off the line
        rect_w = float(read("charge_w")) + (float(read("dc_draw_a")) * bus_v if feeds_line else 0.0) + 15.0
        v_out = float(fields.get("ac_path.out_v", NOMINAL_V)) or NOMINAL_V
        v_in = float(fields.get("ac_path.filtered_v", line_v)) or max(line_v, 1.0)
        if sw["K1"] > 0.5 and v_in <= 1.0:
            # After K1 closes, seed the constant-power rectifier from the
            # energized inlet instead of the discharged filter's voltage floor.
            v_in = max(float(fields.get("ac_path.inlet_v", 0.0)), line_v, 1.0)
        sin = math.sin(math.acos(LOAD_PF))
        s_load = load_w / LOAD_PF * (LOAD_PF + 1j * sin) + 1e-9
        for _ in range(ITERATIONS):
            load_z = v_out ** 2 / s_load.conjugate() if v_out > 1.0 else 1.0e6 + 0j
            pass_z = v_in ** 2 / (pass_w + 0j) if (v_in > 1.0 and pass_w > 0.5) else 1.0e6 + 0j
            rect_z = v_in ** 2 / rect_w + 0j if sw["K1"] > 0.5 else 1.0e6 + 0j
            values = {"line": line_v * (tripped < 0.5), "wiring": 0.15, "bond": 0.5,
                      "load": load_z, "pass_load": pass_z, "U1.in": rect_z, bridge.ref: inverter_v,
                      f"{bridge.ref}.rds": bridge.value, f"{bridge.ref}.float": R_OFF, "T1": ratio}
            for c in bank.components:
                if c.kind == "F":
                    values[c.ref] = 1.0 - tripped
                elif c.kind == "K" and len(c.nodes) == 2:
                    values[c.ref] = sw.get(c.ref, 1.0)
                elif c.kind == "K" and len(c.nodes) == 3:
                    values[f"{c.ref}.line"] = sw["K4.line"]
                    values[f"{c.ref}.inverter"] = sw["K4.inverter"]
                elif c.kind in ("R", "L", "C") and c.side == "ac":
                    values[c.ref] = c.value
                elif c.kind == "MOV":
                    values[c.ref] = R_OFF
                elif c.kind == "T" and c.ref != "T1":
                    values[c.ref] = c.value
            volts, currents = solve(values, 2 * math.pi * LINE_HZ)
            v_out = abs(volts["out"])
            v_in = max(abs(volts["filt"]), 1.0)
        line_a = abs(currents["line"])
        inlet_v = abs(volts["inlet"])
        return {"out": v_out, "pass_through": inlet_v, "inlet_v": inlet_v, "filtered_v": v_in,
                "out_v": v_out, "line_a": line_a, "load_w": load_w if v_out > 1.0 else 0.0,
                "line_draw_w": (volts["inlet"] * currents["line"].conjugate()).real}
    return run


def dc_path(bank: Bank, solve=None):
    """the inverter board's linear chip: the DC network (the pack, its leads, the bus capacitors, the charger
    feeding it, the bridge drawing from it) solved at DC. On the line the PFC carries the bridge; off it, the pack."""
    bridge = next(c for c in bank.components if c.kind == "BRIDGE")
    solve = solve or bank.dc.solve_one

    def run(chip, read, inputs):
        line_ok = float(read("relays")[0]) > 0.5
        draw_a = 0.0 if line_ok else float(read("dc_draw_a"))
        values = {"BT1.ocv": float(read("ocv")), "BT1.r": bank.pack_r,
                  f"{bridge.ref}.draw": draw_a, "U1.out": float(read("charge_a"))}
        external = "BT2" in bank.ref
        if external:                                   # the EXT BATTERY port: [open circuit, ohms]; 0 ohms: nothing on it
            ext_v, ext_r = (float(x) for x in (inputs.get("dc_path.external") or (0.0, 0.0)))
            ext_r = ext_r if ext_r > 0.0 else 1.0e9
            values.update({"BT2.ocv": ext_v, "BT2.r": ext_r})
        for c in bank.components:
            if c.side == "dc" and c.kind in ("R", "C"):
                values[c.ref] = c.value
        volts, _ = solve(values, 0.0)
        bus = volts[bridge.nodes[0]].real
        return {"bus_v": bus,
                "battery_a": ((volts["cells_int"] - volts["cells"]) / bank.pack_r).real,
                "external_a": (volts["bus_int"].real - bus) / ext_r if external else 0.0}
    return run


class UPS:
    """PROTOTYPE runner: one UPS's boards (pcb_ups) ticked as its table would be, at pcb_ups.STEP_HZ. The python
    chips run as nodus's Python row runs them; the two linear chips are the solver above."""

    def __init__(self, mesh, soc=1.0, external=None, *, ac_solver=None, dc_solver=None):
        import pcb_ups
        import ups_chips
        self.mesh = mesh
        self.machine = pcb_ups.ups_machine(mesh)
        pcb_ups.check(mesh, self.machine)
        self.bank = Bank([mesh])
        self.dt = 1.0 / pcb_ups.STEP_HZ
        b = self.bank
        ocv = ups_chips._ocv(soc, int(b.chemistry == "lifepo4")) * b.series
        self.fields = {"battery.soc": soc, "battery.ocv": ocv, "dc_path.bus_v": ocv, "bridge.duty": 0.8,
                       "line_sense.line_sense": NOMINAL_V, "line_sense.out_sense": NOMINAL_V,
                       "ac_path.out_v": NOMINAL_V, "ac_path.filtered_v": NOMINAL_V,
                       "mcu.relays": [1, 1, 0, 0], "led_driver.segments": [0] * ups_chips.DIGITS}
        self.linear = {"ac_path": ac_path(b, self.fields, ac_solver), "dc_path": dc_path(b, dc_solver)}
        # what's on the EXT BATTERY port: an object with source() -> (open circuit, ohms) and draw(amps, dt)
        # (battery_harness.ExternalString), or None
        self.external = external

    def tick(self, line_v, load_w, *, pass_w=0.0, standby=False, avr=True, test=False, power=True):
        import pcb
        ext = list(self.external.source()) if self.external is not None else [0.0, 0.0]
        inputs = {"ac_path.line": line_v, "load_w": load_w, "pass_w": pass_w, "dc_path.external": ext,
                  "mcu.buttons": [float(power), float(standby), float(avr), float(test)]}
        pcb.tick(self.machine, self.fields, inputs, self.linear)
        if self.external is not None:
            self.external.draw(float(self.fields.get("dc_path.external_a", 0.0)), self.dt)
        return self.report()

    def report(self) -> dict:
        """what the panel shows: the MCU's STATS by column, its LEDs, the latched segment words; and the state."""
        import ups_chips
        f = self.fields
        out = dict(zip(ups_chips.STAT_COLUMNS, f.get("mcu.stats", [0.0] * len(ups_chips.STAT_COLUMNS))))
        out.update({f"led_{n}": v for n, v in zip(ups_chips.LEDS, f.get("indicators.lit", [0.0] * 5))})
        out.update(segments=list(f.get("led_driver.segments", [])), soc=f["battery.soc"], bus_v=f["dc_path.bus_v"],
                   battery_a=f.get("dc_path.battery_a", 0.0), line_a=f.get("ac_path.line_a", 0.0),
                   tripped=f.get("breaker.tripped", 0), shutdown=f.get("mcu.shutdown", 0),
                   relays=list(f.get("mcu.relays", [])), duty=f.get("bridge.duty", 0.0),
                   serial=f.get("mcu.serial", 0))
        return out


def readout_text(ups: UPS) -> dict:
    """the readouts as the segments spell them: {column: text}, decoded from the latched words."""
    import ups_chips
    glyph = {v: k for k, v in ups_chips.GLYPH_BITS.items()}
    words = ups.fields.get("led_driver.segments", [])
    out, at = {}, 0
    for column, digits, _ in ups.bank.readouts:
        out[column] = "".join(glyph.get(int(w) & 0x7F, "?") for w in words[at:at + digits])
        at += digits
    return out


def shown(ups: UPS):
    """a copy of the UPS's mesh lit as its boards say: every digit's segments from the LED driver's latched words
    (the SPI frame the display adapter sent), the status LEDs from the indicators, the bars from the MCU's STATS.
    So a photograph shows the running state, not the values the mesh was built with."""
    import copy
    import led_parts
    import ups_chips
    mesh = copy.deepcopy(ups.mesh)
    words = list(ups.fields.get("led_driver.segments", []))
    offsets, at = {}, 0
    for column, digits, _ in ups.bank.readouts:
        offsets[column] = at
        at += digits
    stats = dict(zip(ups_chips.STAT_COLUMNS, ups.fields.get("mcu.stats", [0.0] * len(ups_chips.STAT_COLUMNS))))
    lit_leds = dict(zip(ups_chips.LEDS, ups.fields.get("indicators.lit", [0.0] * len(ups_chips.LEDS))))
    undark = {v: k for k, v in led_parts.DARK.items()}
    bit = {letter: k for k, letter in enumerate("abcdefg")}
    digit_word = {}
    for p in mesh.parts:
        s = (p.attributes or {}).get("seven_segment")
        if s and s.get("column") in offsets:
            k = offsets[s["column"]] + s["index"]
            digit_word[p.identity] = int(words[k]) if k < len(words) else 0
    for p in mesh.parts:
        a = p.attributes or {}
        letter = a.get("segment")
        if letter:
            carrier = p.identity.rsplit("_", 1)[0]
            if carrier in digit_word:
                w = digit_word[carrier]
                on = bool(w & 0x80) if letter == "dp" else bool(w & (1 << bit[letter]))
                base = p.material[:-4] if p.material.endswith("-off") else p.material
                p.material = base if on else base + "-off"
        bar = a.get("bar")
        if bar and bar.get("column") in stats:
            on = bar["index"] < round(min(max(stats[bar["column"]] / 100.0, 0.0), 1.0) * bar["cells"])
            base = p.material[:-4] if p.material.endswith("-off") else p.material
            p.material = base if on else base + "-off"
        name = p.identity.rsplit(".", 1)[-1]
        if name.startswith("led_status_") and name[11:] in lit_leds and p.part_role == "indicator":
            lens = undark.get(p.material, p.material)
            p.material = lens if lit_leds[name[11:]] > 0.5 else led_parts.DARK.get(lens, lens)
    return mesh
