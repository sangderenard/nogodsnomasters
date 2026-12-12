"""Battery cells as machines' state: one law for every cell, run in batch off a state tensor.

A battery, wherever it sits (the UPS's internal pack, a car battery on the floor, a monolight's pack), is
cells: each cell's charge is the state, and one step advances every cell in the batch at once. `cell_step` is
that step in AbstractTensor operations only, so Turing can compile it to a batched CPU row (the batch is every
cell of every battery on the canvas; mixed chemistries share the row, each cell carrying its own curve and
constants as columns). `CellBank` runs it on the numpy backend: the PROTOTYPE of that row.

Per cell, per step (dt seconds, current i amps, + discharging):

    drawn   = i * max(i / i20, 1) ** (peukert - 1)      discharging (Peukert: a heavy draw yields less)
            = charge_eff * i                            charging
    soc'    = clamp(soc - drawn dt / (3600 Ah), 0, 1)
    ocv     = the cell's open-circuit curve at soc' (piecewise linear through its knots)
    v       = ocv - i r                                 its terminal volts at that current

A battery is cells in series and parallel (`Battery`): its open-circuit volts and resistance are its cells',
summed down the string; the current through each cell is the string's divided among its parallel strands.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

#: knots of an open-circuit curve: up to this many points (shorter curves repeat their last point)
KNOTS = 6


@dataclass(frozen=True)
class Cell:
    """One electrochemical cell: its chemistry, its open-circuit curve (charge -> volts), its internal
    resistance at its rated capacity, Peukert's exponent, its charge and cutoff volts."""
    name: str
    chemistry: str
    capacity_ah: float
    r_ohm: float
    curve_soc: tuple
    curve_v: tuple
    peukert: float
    charge_v: float
    cutoff_v: float
    charge_eff: float = 0.95
    mass_kg: float = 0.0

    @property
    def nominal_v(self) -> float:
        return float(np.interp(0.5, self.curve_soc, self.curve_v))


#: the cells the machines use. A lead-acid cell is one of a 12 V block's six.
CELLS = {
    # a flooded starting/deep-cycle cell (a group-31 car battery's): 105 Ah
    "lead-acid-105ah": Cell("lead-acid-105ah", "lead-acid", 105.0, 0.0006,
                            (0.0, 0.1, 0.5, 0.9, 1.0), (1.93, 1.96, 2.03, 2.10, 2.13), 1.25, 2.40, 1.75,
                            mass_kg=4.2),
    # an AGM cell of a 9 Ah VRLA block (the UPS's own pack)
    "agm-9ah": Cell("agm-9ah", "agm", 9.0, 0.003,
                    (0.0, 0.1, 0.5, 0.9, 1.0), (11.6 / 6, 11.75 / 6, 12.2 / 6, 12.65 / 6, 12.85 / 6), 1.15,
                    2.40, 1.75, mass_kg=0.45),
    # a 32700 LiFePO4 cell, 6 Ah
    "lfp-32700": Cell("lfp-32700", "lifepo4", 6.0, 0.006,
                      (0.0, 0.05, 0.2, 0.8, 0.95, 1.0), (2.8, 3.0, 3.22, 3.30, 3.35, 3.45), 1.03, 3.55, 2.9,
                      charge_eff=0.99, mass_kg=0.14),
}


@dataclass(frozen=True)
class Battery:
    """A battery: `series` cells in a string, `parallel` strings, of one `cell`."""
    name: str
    cell: str
    series: int
    parallel: int = 1

    @property
    def spec(self) -> Cell:
        return CELLS[self.cell]

    @property
    def cells(self) -> int:
        return self.series * self.parallel

    @property
    def capacity_ah(self) -> float:
        return self.spec.capacity_ah * self.parallel

    @property
    def r_ohm(self) -> float:
        return self.spec.r_ohm * self.series / self.parallel

    @property
    def nominal_v(self) -> float:
        return self.spec.nominal_v * self.series


#: batteries by name
BATTERIES = {
    "car-group-31": Battery("car-group-31", "lead-acid-105ah", 6),
    "vrla-12v-9ah": Battery("vrla-12v-9ah", "agm-9ah", 6),
}


def _knots(cell: Cell):
    xs = list(cell.curve_soc) + [cell.curve_soc[-1]] * (KNOTS - len(cell.curve_soc))
    ys = list(cell.curve_v) + [cell.curve_v[-1]] * (KNOTS - len(cell.curve_v))
    return xs, ys


def cell_step(AT, soc, current, dt, capacity_ah, r_ohm, peukert, charge_eff, knot_soc, knot_v):
    """one step of a batch of cells, AbstractTensor operations only. soc, current, capacity_ah, r_ohm, peukert,
    charge_eff: [B, 1]; knot_soc, knot_v: [B, KNOTS], each row a cell's open-circuit curve; dt a number.
    Returns (soc', ocv, terminal volts), each [B, 1]."""
    i20 = capacity_ah / 20.0
    ratio = (current / i20).clamp(min=1.0)
    drawn = AT.where(current > 0.0, current * ((peukert - 1.0) * ratio.log()).exp(), charge_eff * current)
    soc_next = (soc - drawn * dt / (3600.0 * capacity_ah)).clamp(min=0.0, max=1.0)
    # the curve, piecewise linear: its first knot's volts, plus each segment's slope over the part of it passed
    span = knot_soc[:, 1:] - knot_soc[:, :-1]
    rise = knot_v[:, 1:] - knot_v[:, :-1]
    slope = AT.where(span > 1e-12, rise / span.clamp(min=1e-12), span * 0.0)
    passed = (soc_next - knot_soc[:, :-1]).clamp(min=0.0)
    passed = AT.where(passed < span, passed, span)
    ocv = knot_v[:, :1] + (slope * passed).sum(dim=1, keepdim=True)
    return soc_next, ocv, ocv - current * r_ohm


class CellBank:
    """PROTOTYPE of the batched cell row: every cell of some batteries in one state tensor, stepped together by
    cell_step on AbstractTensor's numpy backend. Batteries are added as strings; a step takes each battery's
    string current and returns each battery's open-circuit and terminal volts."""

    def __init__(self):
        self.batteries = []          # (name, Battery, first row, rows)
        self.rows = 0
        self._cols = {k: [] for k in ("capacity_ah", "r_ohm", "peukert", "charge_eff", "knot_soc", "knot_v")}
        self.soc = np.zeros((0, 1))

    def add(self, name, battery: Battery, soc=1.0):
        c = battery.spec
        xs, ys = _knots(c)
        n = battery.cells
        for _ in range(n):
            self._cols["capacity_ah"].append([c.capacity_ah])
            self._cols["r_ohm"].append([c.r_ohm])
            self._cols["peukert"].append([c.peukert])
            self._cols["charge_eff"].append([c.charge_eff])
            self._cols["knot_soc"].append(xs)
            self._cols["knot_v"].append(ys)
        self.batteries.append((name, battery, self.rows, n))
        self.rows += n
        self.soc = np.vstack([self.soc, np.full((n, 1), float(soc))])
        return self

    def _tensor(self, a):
        from src.common.tensors.abstraction import AbstractTensor as AT
        from src.common.tensors.numpy_backend import NumPyTensorOperations
        return AT.get_tensor(np.asarray(a, np.float64), cls=NumPyTensorOperations)

    def open_circuit(self, name) -> float:
        """a battery's open-circuit volts now: its cells' summed down a string."""
        _, bat, first, n = next(b for b in self.batteries if b[0] == name)
        xs, ys = _knots(bat.spec)
        cells = [float(np.interp(s, xs, ys)) for s in self.soc[first:first + n, 0]]
        return sum(cells) / bat.parallel

    def step(self, currents: dict, dt: float) -> dict:
        """advance every cell one step; `currents` {battery: string amps, + discharging}. Returns {battery:
        (open-circuit volts, terminal volts, charge)}."""
        from src.common.tensors.abstraction import AbstractTensor as AT
        i = np.zeros((self.rows, 1))
        for name, bat, first, n in self.batteries:
            i[first:first + n, 0] = currents.get(name, 0.0) / bat.parallel
        T = self._tensor
        soc, ocv, v = cell_step(AT, T(self.soc), T(i), dt, *(T(self._cols[k]) for k in
                                ("capacity_ah", "r_ohm", "peukert", "charge_eff", "knot_soc", "knot_v")))
        self.soc = np.asarray(soc.data if hasattr(soc, "data") else soc, np.float64).reshape(-1, 1)
        ocv = np.asarray(ocv.data if hasattr(ocv, "data") else ocv, np.float64).ravel()
        v = np.asarray(v.data if hasattr(v, "data") else v, np.float64).ravel()
        out = {}
        for name, bat, first, n in self.batteries:
            out[name] = (float(ocv[first:first + n].sum()) / bat.parallel,
                         float(v[first:first + n].sum()) / bat.parallel,
                         float(self.soc[first:first + n].mean()))
        return out


def string_open_circuit(batteries, socs) -> float:
    """batteries in series (a string of them, as four car batteries make 48 V): their open-circuit volts summed."""
    return sum(float(np.interp(s, *_knots(b.spec))) * b.series for b, s in zip(batteries, socs))


# ---------------------------------------------------------------------
#  THE ROW: cell_step as a Nodus row (nodus/tools/turing_row_tool_compiler.py)
# ---------------------------------------------------------------------
#: the row's form of cell_step: plain tensor arithmetic (no where, no slicing), the curve's segments handed in as
#: constant columns (each cell's knots' start, span, slope and first volts: `row_constants`), so the compiled row
#: is the batch's step and nothing else. Discharging and charging are blended by a step on the current's sign.
CELL_ROW_SOURCE = '''
def cell_row(soc, current, dt, capacity_ah, r_ohm, peukert, charge_eff, knot_lo, span, slope, v0):
    i20 = capacity_ah / 20.0
    ratio = (current / i20).clamp(min=1.0)
    out = (current * 1000000.0).clamp(min=0.0, max=1.0)
    drawn = out * current * ((peukert - 1.0) * ratio.log()).exp() + (1.0 - out) * charge_eff * current
    soc_next = (soc - drawn * dt / (3600.0 * capacity_ah)).clamp(min=0.0, max=1.0)
    passed = (soc_next - knot_lo).clamp(min=0.0)
    passed = passed - (passed - span).clamp(min=0.0)
    ocv = v0 + (slope * passed).sum(dim=1, keepdim=True)
    volts = ocv - current * r_ohm
    return soc_next, ocv, volts
'''
CELL_ROW_INPUTS = ("soc", "current", "dt", "capacity_ah", "r_ohm", "peukert", "charge_eff", "knot_lo", "span",
                   "slope", "v0")
CELL_ROW_OUTPUTS = ("soc_next", "ocv", "volts")


def row_shapes(batch):
    seg = KNOTS - 1
    return {**{n: [batch, 1] for n in ("soc", "current", "dt", "capacity_ah", "r_ohm", "peukert", "charge_eff",
                                      "v0", "soc_next", "ocv", "volts")},
            **{n: [batch, seg] for n in ("knot_lo", "span", "slope")}}


def row_constants(cell: Cell) -> dict:
    """A cell's constant columns for the row: its curve's segments and its constants."""
    xs, ys = _knots(cell)
    lo, span, slope = [], [], []
    for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        lo.append(x0)
        span.append(x1 - x0)
        slope.append((y1 - y0) / (x1 - x0) if x1 - x0 > 1e-12 else 0.0)
    return {"capacity_ah": cell.capacity_ah, "r_ohm": cell.r_ohm, "peukert": cell.peukert,
            "charge_eff": cell.charge_eff, "knot_lo": lo, "span": span, "slope": slope, "v0": ys[0]}


def row_request(output_dir, *, batch=64, turing_root=None, backend="llvm"):
    """Write the cell row's request (a batch of `batch` cells: every cell of every battery on a canvas, mixed
    chemistries side by side) -> its path."""
    import hot_light_rows
    return hot_light_rows.write_row_request("cell_row", CELL_ROW_SOURCE, CELL_ROW_INPUTS, CELL_ROW_OUTPUTS, batch,
                                            output_dir, turing_root=turing_root, backend=backend,
                                            shapes=row_shapes(batch))
