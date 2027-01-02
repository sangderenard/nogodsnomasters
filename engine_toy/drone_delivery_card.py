"""Routed five-channel analogue current-driver carrier and settled electrical bench."""

from dataclasses import asdict, dataclass
from functools import lru_cache
import json
import math
from pathlib import Path

import numpy as np

import board_layout as bl
from drone_avionics import _connect, _route
from light_table_parts import kit


BOARD_SIZE = (120., 62.)
SUPPLY_V = 5.
LIMIT_W = 20.
CHANNELS = ("red", "green", "blue", "nir", "uv")
POWER_PINS = ("VCC", "RETURN") * 5
COMMAND_PINS = (*tuple(f"CMD_{name.upper()}" for name in CHANNELS), "RETURN")
OUTPUT_PINS = tuple(net for name in CHANNELS for net in ("VCC", f"LOAD_{name.upper()}_RETURN"))
_AMP_SECTIONS = ((1, 2, 3), (7, 6, 5))


@dataclass(frozen=True)
class DriverSpec:
    """A plug-in pass stage and its modeled load, SI units at its contacts."""

    label: str
    input_v: float
    current_cap_a: float
    threshold_a: float
    rated_optical_w: float
    load_ohm: float
    sense_ohm: float
    pass_min_ohm: float
    sense_rating_w: float
    pass_rating_w: float
    idle_a: float = .001
    pass_device: str = "linear pass module"

    def __post_init__(self):
        numbers = (self.input_v, self.current_cap_a, self.threshold_a, self.rated_optical_w,
                   self.load_ohm, self.sense_ohm, self.pass_min_ohm, self.sense_rating_w,
                   self.pass_rating_w, self.idle_a)
        if (not self.label or not self.pass_device or not all(math.isfinite(v) for v in numbers)
                or self.input_v != SUPPLY_V or not 0 <= self.threshold_a < self.current_cap_a
                or not all(v > 0 for v in (self.load_ohm, self.sense_ohm, self.pass_min_ohm,
                                           self.sense_rating_w, self.pass_rating_w))
                or self.idle_a < 0 or not 0 <= self.rated_optical_w <= self.current_cap_a ** 2 * self.load_ohm
                or self.current_cap_a ** 2 * self.sense_ohm > self.sense_rating_w):
            raise ValueError("Use a compatible 5 V driver, positive physical values and rated contacts")


def cps_drivers():
    """The existing CPS-class pen assumptions, separate from switched-source experiments."""
    volts, current = kit("cps_supply_v"), kit("cps_supply_current_a")
    threshold = current * kit("cps_threshold_fraction")
    return tuple(DriverSpec(f"CPS {name}", volts, current, threshold, kit("cps_power_w"),
                            volts / current, .22, .12, .50, .60) for name in CHANNELS)


def demonstration_drivers():
    """Nonemitting load bank that can bring the common switched source onto its limit."""
    return tuple(DriverSpec(f"Load fixture {name}", SUPPLY_V, 1.05, 0., 0., 3.9, .22, .12, .50, 2.)
                 for name in CHANNELS)


@lru_cache(maxsize=6)
def card(drivers=cps_drivers()):
    """Share one supply plane, but give each controlled return its own shunt and loop."""
    if len(drivers) != len(CHANNELS) or not all(isinstance(spec, DriverSpec) for spec in drivers):
        raise ValueError("Fit one explicit driver specification per source position")
    parts, nets, models = [], {}, {}

    def fit(ref, footprint, label, at, signals, kind="header", model=None):
        parts.append(bl.Component(ref, footprint, label, at, kind=kind))
        for pin, signal in enumerate(signals, 1):
            _connect(nets, signal, ref, pin)
        if model is not None:
            models[ref] = model

    fit("JIN", bl.idc(10), "5V SWITCHED SOURCE", (18., 53.), POWER_PINS)
    fit("JCMD", bl.idc(6), "FIVE ANALOG SETPOINTS", (54.61, 55.88), COMMAND_PINS)
    fit("JOUT", bl.idc(10), "FIVE LOAD PAIRS", (101., 53.), OUTPUT_PINS)
    for pos, x in enumerate((26., 60., 94.), 1):
        fit(f"U{pos}", bl.dip(8), "LM358N", (x, 40.), (), "ic")
        _connect(nets, "VCC", f"U{pos}", 8)
        _connect(nets, "RETURN", f"U{pos}", 4)
        fit(f"CB{pos}", bl.disc(2.54), "100nF", (x+9., 46.), ("VCC", "RETURN"),
            "capacitor", {"value_si": 100e-9})
    for index, (name, spec, x) in enumerate(zip(CHANNELS, drivers, (14., 37., 60., 83., 106.), strict=True), 1):
        gate, sense, demand, setting = (f"{prefix}_{index}" for prefix in ("gate", "sense", "demand", "setpoint"))
        fit(f"JDRV{index}", bl.idc(6), f"{name.upper()} PASS STAGE", (x, 25.),
            ("VCC", "RETURN", gate, sense, f"LOAD_{name.upper()}_RETURN", sense),
            model={"driver": asdict(spec)})
        fit(f"RS{index}", bl.axial(10.16), f"{spec.sense_ohm:g} OHM {spec.sense_rating_w:g}W", (x, 15.), (sense, "RETURN"),
            "resistor", {"value_si": spec.sense_ohm, "rating_w": spec.sense_rating_w})
        fit(f"RF{index}", bl.axial(7.62), "1K", (x, 34.), (COMMAND_PINS[index-1], setting),
            "resistor", {"value_si": 1000.})
        fit(f"CF{index}", bl.disc(2.54), "100nF", (x, 28.9), (setting, "RETURN"),
            "capacitor", {"value_si": 100e-9})
        fit(f"RG{index}", bl.axial(7.62), "1K", (x, 7.), (demand, gate), "resistor", {"value_si": 1000.})
        op = f"U{(index+1)//2}"
        for pin, net in zip(_AMP_SECTIONS[(index-1)%2], (demand, sense, setting), strict=True):
            _connect(nets, net, op, pin)
    _connect(nets, "unused_amp", "U3", 7)
    _connect(nets, "unused_amp", "U3", 6)
    _connect(nets, "RETURN", "U3", 5)
    for index, at in enumerate(bl.hole_points(*BOARD_SIZE), 1):
        fit(f"MH{index}", bl.mount_hole(), "CARRIER MOUNT", at, (), "mount-hole")
    design = bl.Design("drone-delivery-source", *BOARD_SIZE, parts, nets, title="FIVE AXIS OPTICAL SOURCE DRIVE",
                       rules="coarse-socket", planes={"VCC": 1, "RETURN": 2}, component_models=models)
    return _route(design)


def _copper(job, leads, feed):
    """Read the installed pin order before using its branch equivalents."""
    if job.unrouted:
        raise ValueError("The source card has unfinished copper")
    contacts = {(ref, int(number)): net for net, pads in job.design.nets.items() for ref, number in pads}
    for ref, signals in (("JIN", POWER_PINS), ("JCMD", COMMAND_PINS), ("JOUT", OUTPUT_PINS)):
        if tuple(contacts[ref, pin] for pin in range(1, len(signals)+1)) != signals:
            raise ValueError(f"The source card has an incorrect {ref} pinout")
    specs, shunts = [], []
    for index in range(1, len(CHANNELS)+1):
        ref = f"JDRV{index}"
        spec = DriverSpec(**job.design.component_models[ref]["driver"])
        rs = job.design.component_models[f"RS{index}"]
        if (rs["value_si"] != spec.sense_ohm or rs["rating_w"] != spec.sense_rating_w
                or contacts[ref, 1] != "VCC" or contacts[ref, 2] != "RETURN"
                or contacts[ref, 5] != contacts["JOUT", 2*index]
                or contacts[ref, 4] != contacts[ref, 6] or contacts[ref, 6] != contacts[f"RS{index}", 1]
                or contacts[f"RS{index}", 2] != "RETURN"):
            raise ValueError(f"The fitted regulator {ref} does not sense its own return")
        specs.append(spec)
        shunts.append(rs["value_si"])
    if set(leads) != set(range(len(CHANNELS))):
        raise ValueError("Supply one paired copper measurement per channel")
    lead = np.asarray([leads[k] for k in range(len(CHANNELS))], dtype=float)
    feed = np.asarray(feed, dtype=float)
    if (lead.shape != (len(CHANNELS), 2) or feed.shape != (2,) or not np.isfinite(lead).all()
            or not np.isfinite(feed).all() or (lead < 0).any() or (feed < 0).any()):
        raise ValueError("Copper resistance needs a nonnegative finite pair per cable")
    return tuple(specs), np.asarray(shunts), lead, feed


def measure(job, settings, *, lead_ohms=None, feed_ohms=None, limit_w=LIMIT_W):
    """Measure settled DC voltages using actual card nets and Electrofluid primitives.

    Series pass resistances represent the DC equilibrium of the fitted current
    feedback loops with a finite full-on resistance. The external switched
    supply's power foldback is an averaged ceiling. No switching ripple,
    regulator stability, measured diode IV or thermal transient is inferred.
    """
    from pcb_sim.pcb_sim import PCB, R, VSource
    from scipy.optimize import brentq

    if (set(settings) != set(range(len(CHANNELS))) or not all(math.isfinite(v) and 0 <= v <= 1 for v in settings.values())
            or not math.isfinite(limit_w) or not 0 <= limit_w <= LIMIT_W):
        raise ValueError("Supply five command fractions and a valid shared power ceiling")
    if lead_ohms is None:
        lead_ohms = dict.fromkeys(range(len(CHANNELS)), (0., 0.))
    specs, shunts, lead, feed = _copper(job, lead_ohms, (0., 0.) if feed_ohms is None else feed_ohms)
    target = np.array([spec.threshold_a + settings[k]*(spec.current_cap_a-spec.threshold_a)
                       if settings[k] else 0. for k, spec in enumerate(specs)])
    module_ohm = np.array([spec.load_ohm for spec in specs])
    pass_min = np.array([spec.pass_min_ohm for spec in specs])
    idle_g = np.array([spec.idle_a / spec.input_v for spec in specs])
    base = module_ohm + shunts + lead.sum(axis=1)
    source_r = feed.sum()

    def equilibrium(volts):
        def currents(bus):
            return np.minimum(target, bus / (base + pass_min))

        def balance(bus):
            return bus + source_r * (currents(bus).sum() + bus * idle_g.sum()) - volts

        bus = brentq(balance, 0., volts) if source_r and volts else volts
        return bus, currents(bus)

    def supply_w(volts):
        bus, amps = equilibrium(volts)
        return volts * (amps.sum() + bus * idle_g.sum())

    requested_w = float(supply_w(SUPPLY_V))
    limited = requested_w > limit_w
    source_v = brentq(lambda v: supply_w(v)-limit_w, 0., SUPPLY_V) if limited and limit_w else (
        0. if limited else SUPPLY_V)
    expected_bus, expected_amps = equilibrium(source_v)
    transistor = np.full(len(CHANNELS), 1.e12)
    active = expected_amps > 0.
    transistor[active] = np.maximum(pass_min[active], expected_bus / expected_amps[active] - base[active])

    circuit = PCB()
    ground = circuit.ground()
    supply = circuit.net("switched source positive")
    source = VSource(circuit, supply, ground, Vdc=source_v)

    def lead_node(a, ohm, name):
        if not ohm:
            return a
        b = circuit.net(name)
        R(circuit, a, b, ohm, name=name)
        return b

    pos = lead_node(supply, feed[0], "JIN.VCC")
    ret = lead_node(ground, feed[1], "JIN.RETURN")
    branches = []
    for index, spec in enumerate(specs):
        suffix = str(index + 1)
        load_hi = lead_node(pos, lead[index, 0], f"load+{suffix}")
        sense = circuit.net(f"sense-{suffix}")
        load_lo = circuit.net(f"load-{suffix}")
        pass_in = lead_node(load_lo, lead[index, 1], f"JOUT.return-{suffix}")
        R(circuit, load_hi, load_lo, module_ohm[index], name=f"load{suffix}")
        R(circuit, pass_in, sense, transistor[index], name=f"pass{suffix}")
        R(circuit, sense, ret, shunts[index], name=f"RS{suffix}")
        if idle_g[index]:
            R(circuit, pos, ret, 1. / idle_g[index], name=f"driver bias {suffix}")
        branches.append((load_hi, load_lo, sense))
    sim = circuit.build_sim(480.)
    solved = sim.step()
    volts = lambda net: float(sim.node_voltage(solved, net))  # noqa: E731
    bus = volts(pos) - volts(ret)
    amps = np.array([(volts(a)-volts(b)) / r for (a,b,_), r in zip(branches, module_ohm, strict=True)])
    input_w = float(-source.power(solved, sim._state_dict()))
    total_a = float(amps.sum() + bus * idle_g.sum())
    feed_w = total_a ** 2 * source_r
    rows = []
    for k, spec in enumerate(specs):
        current = float(amps[k])
        load_w = current ** 2 * module_ohm[k]
        pass_w = current ** 2 * transistor[k]
        shunt_w = current ** 2 * shunts[k]
        wire_w = current ** 2 * lead[k].sum()
        idle_w = bus ** 2 * idle_g[k]
        gain = float(np.clip((current-spec.threshold_a)/(spec.current_cap_a-spec.threshold_a), 0., 1.))
        optical_w = spec.rated_optical_w * gain
        headroom = bus - target[k] * (base[k] + pass_min[k])
        if pass_w > spec.pass_rating_w + 1.e-9 or shunt_w > spec.sense_rating_w + 1.e-9 or optical_w > load_w + 1.e-9:
            raise ValueError(f"{spec.label} exceeds its fitted DC ratings")
        driver_w = pass_w + shunt_w + idle_w
        rows.append(dict(channel=k, current_a=current, requested_a=float(target[k]), load_v=current*module_ohm[k],
                         load_w=load_w, pass_w=pass_w, sense_w=shunt_w, driver_w=driver_w,
                         lead_w=wire_w, electrical_w=load_w+driver_w+wire_w, optical_w=optical_w,
                         gain=gain, compliance_headroom_v=headroom,
                         state="open" if not active[k] else "compliance" if headroom < -1.e-8 else "regulated"))
    if not np.isclose(input_w, feed_w + sum(r["electrical_w"] for r in rows), atol=1.e-8):
        raise ValueError("The settled source input does not balance the measured branch losses")
    return dict(amps={k: r["current_a"] for k,r in enumerate(rows)}, gains={k: r["gain"] for k,r in enumerate(rows)},
                channels=rows, rail_v=bus, source_v=source_v, common_feed_drop_v=source_v-bus,
                common_feed_loss_w=feed_w, supply_a=total_a, supply_w=input_w, requested_w=requested_w, limited=limited)


@dataclass(frozen=True)
class Pickup:
    job: bl.Job
    board: object
    inspection: dict


def fabricate(folder=None, *, drivers=cps_drivers()):
    """Machine and check the real finished carrier through the Diagnostic Fabricator."""
    from card_diagnostic_bench import diagnostic_fabricator
    from fab_chips import drill_hits

    job = card(drivers)
    server = diagnostic_fabricator()
    order, short = server.fabricate(job)
    if short:
        raise RuntimeError(f"Five-channel board stock shortfall: {short}")
    for tick in range(4000):
        server.tick(15.)
        if order.state in {"done", "failed"}:
            break
    if order.state != "done" or len(server.bus.finished_outputs) != 1:
        raise RuntimeError(f"Five-channel carrier fabrication ended in {order.state}")
    board, = server.bus.finished_outputs.values()
    files = bl.fabrication_files(job)
    parts = {part.ref for part in job.design.components if part.requires_placement}
    hits = drill_hits(files[f"{job.design.name}.drl"])
    drill = {(x,y) for x,y,_ in hits}
    rivets = {(x,y) for x,y,diameter in hits if diameter == bl.VIA_DRILL}
    if (board.where != "done" or board.fabrication_key != bl.fabrication_key(files) or set(board.placed) != parts
            or set(board.soldered) != parts or set(board.holes) != drill or set(board.riveted) != rivets):
        raise RuntimeError("The finished carrier differs from the ordered plates, drills or solder joints")
    inspection = dict(state=order.state, fabrication_key=board.fabrication_key, soldered=sorted(parts),
                      holes=len(drill), riveted=len(rivets), simulated_ticks=tick+1, channels=list(CHANNELS))
    if folder is not None:
        folder = Path(folder)
        bl.write(job, folder)
        (folder / "fabrication-receipt.json").write_text(json.dumps(inspection, indent=2) + "\n", encoding="utf-8")
    return Pickup(job, board, inspection)
