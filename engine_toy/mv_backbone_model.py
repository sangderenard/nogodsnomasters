"""The estate backbone's electrical model: 12.47 kV, three-phase, 60 Hz phasors.

The backbone is one simulation of its own, bounded by transformers and the
service point. It is built here on spectral-analyzer's complex phasor network
(electrical_tensor_network): overhead spans as coupled three-phase series
impedances from their conductors' real positions on the poles (Carson's
simplified earth return, the multigrounded neutral Kron-reduced into the
phases), underground runs as concentric-neutral cables (pi sections with
their insulation's capacitance), and each building transformer as its
series impedance and magnetising branch, referred to the primary.

Everything constant is then baked: the network's internal nodes are
eliminated exactly (bake_linear_circuit, the Schur complement), leaving only
its PORTS -- the nodes where something outside the backbone acts on it:

* ``city``: the service point, where the city's own simulation (its
  Thevenin source, behind the utility's switch and metering) connects;
* ``recloser``: the line side of our recloser, so the recloser is a switch
  between the city ports and these, stamped while the backbone runs;
* one port per transformer winding, at the transformer's secondary referred
  to the primary: where that building's (or the plant's) own simulation
  connects.

At run time every boundary arrives as a Norton equivalent on its ports (an
admittance and a current, in its own winding's volts and amps), a frame late:
each boundary input is a delayed input that tears the loop between two
simulations, and the delay is the stated loss of that tear. The backbone
stamps them, solves the port system, and gives each boundary back its port
voltages. A source (the city, the plant's generator head) and a load are the
same thing to it: a complex Norton pair, so reactive power crosses every
boundary as well as real power.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import numpy as np

HZ = 60.0
MU0 = 4e-7*math.pi
EPS0 = 8.8541878128e-12
EARTH_RESISTIVITY = 100.0        # ohm metre, the value Carson's simplified form is usually quoted at

#: 1/0 ACSR "Raven" at 75 C (Kersting, Distribution System Modeling, appendix B): ohm/m and GMR in metres.
ACSR_1_0 = {"r": .8960/1609.344, "gmr": .00446*.3048}
#: 15 kV 1/0 Al EPR concentric-neutral cable (16 x #14 Cu neutral): conductor and neutral ohm/m at 90 C,
#: the conductor's GMR, the neutral strands' circle radius, and the insulation's radii and permittivity.
MV_CABLE = {"r_conductor": .000690, "r_neutral": .000518, "gmr": .0111*.3048, "neutral_radius": .0120,
            "insulation_inner": .0052, "insulation_outer": .0110, "permittivity": 3.0}
#: X/R of distribution transformers by size class, and excitation current (per unit of rated) at 0.2 pf.
X_OVER_R = {1: 1.5, 3: 4.5}
EXCITATION_PU = .01


def spectral_root() -> Path:
    """The spectral-analyzer checkout beside this one (SPECTRAL_ANALYZER_ROOT overrides)."""
    named = os.environ.get("SPECTRAL_ANALYZER_ROOT")
    if named:
        return Path(named)
    here = Path(__file__).resolve()
    for parent in here.parents:
        found = parent / "spectral-analyzer"
        if (found / "electrical_tensor_network.py").is_file():
            return found
    raise FileNotFoundError("spectral-analyzer is not beside this checkout; set SPECTRAL_ANALYZER_ROOT")


def _network():
    root = str(spectral_root())
    if root not in sys.path:
        sys.path.insert(0, root)
    import electrical_tensor_network as etn
    return etn


def carson_phase_impedance(conductors: dict, conductor=ACSR_1_0, rho=EARTH_RESISTIVITY, hz=HZ) -> np.ndarray:
    """ohm/m: the 3x3 phase impedance of an overhead line from its conductors' positions (A, B, C, N in metres,
    any frame), Carson's simplified earth return, the neutral Kron-reduced."""
    names = ("A", "B", "C", "N")
    at = {n: np.asarray(conductors[n], float) for n in names}
    omega = 2*math.pi*hz
    earth = 658.5*math.sqrt(rho/hz)
    z = np.empty((4, 4), complex)
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            distance = conductor["gmr"] if i == j else float(np.linalg.norm(at[a]-at[b]))
            z[i, j] = (conductor["r"] if i == j else 0.)+omega*MU0/8+1j*omega*MU0/(2*math.pi)*math.log(earth/distance)
    return z[:3, :3]-np.outer(z[:3, 3], z[3, :3])/z[3, 3]


def cable_series_impedance(cable=MV_CABLE, hz=HZ) -> complex:
    """ohm/m: a concentric-neutral cable's loop impedance, its current returning on its own neutral."""
    omega = 2*math.pi*hz
    return (cable["r_conductor"]+cable["r_neutral"]
            +1j*omega*MU0/(2*math.pi)*math.log(cable["neutral_radius"]/cable["gmr"]))


def cable_capacitance(cable=MV_CABLE) -> float:
    """F/m: the cable's insulation between conductor screen and neutral."""
    return 2*math.pi*EPS0*cable["permittivity"]/math.log(cable["insulation_outer"]/cable["insulation_inner"])


def _midpoint_positions(span: dict) -> dict:
    """A span's conductors at mid-span (each conductor halfway between its two insulators)."""
    return {name: (np.asarray(ends[0], float)+np.asarray(ends[1], float))/2 for name, ends in span["conductors"].items()}


def _length(span: dict) -> float:
    a, b = (np.asarray(e, float) for e in span["conductors"]["A"])
    return float(np.linalg.norm(b-a))


def _pole_key(identity: str) -> str:
    return identity.split("/")[-1].removesuffix(".body")


def build(record: dict, *, extra=(), sources=(), branches=()):
    """The backbone as a phasor circuit, its port table, and the port names in order.

    Returns (circuit, ports) where ports is a list of {"name", "boundary", "scale"}: scale is the winding's turns
    ratio (port volts = scale x the boundary's own volts)."""
    etn = _network()
    hz = float(record.get("hz", HZ))
    omega = 2*math.pi*hz
    phase_v = float(record["line_kv"])*1e3/math.sqrt(3.)
    elements = list(branches)
    stamps = []
    ports = [{"name": f"svc.{p}", "boundary": "city", "scale": 1.} for p in "ABC"]
    ports += [{"name": f"p1.{p}", "boundary": "recloser", "scale": 1.} for p in "ABC"]
    # The service ports hold nothing of the backbone's: the utility's span, switch and metering are the city's
    # simulation, and the recloser joins them to pole 1 only while it runs. Each keeps its floor to ground.
    for p in "ABC":
        elements.append(etn.ImpedanceBranch(f"svc.{p}.floor", f"svc.{p}", etn.GROUND, 1/GMIN_S))

    def bus(pole: str, phase: str) -> str:
        # a pole's bus, or the primary bushings of a pad-mount at the end of its cable
        named = {"pole-1": "p1", "pole-2": "p2", "pole-3": "p3"}.get(pole)
        return f"{named}.{phase}" if named else f"{pole}/hv.{phase}"

    for span in record["spans"]:
        a, b = _pole_key(span["from"]), _pole_key(span["to"])
        z = carson_phase_impedance(_midpoint_positions(span))*_length(span)
        y = np.linalg.inv(z)
        block = np.block([[y, -y], [-y, y]])
        stamps.append(etn.AdmittanceStamp(span["id"], tuple(bus(a, p) for p in "ABC")+tuple(bus(b, p) for p in "ABC"),
                                          _torch(block[None]), _torch(np.zeros((1, 6)))))
    series, shunt = cable_series_impedance(), cable_capacitance()
    for cable in record.get("cables", ()):
        far = cable["to"] or cable["id"]
        for p in cable["phases"]:
            start, end = bus(cable["from"], p), bus(far, p)
            elements.append(etn.ImpedanceBranch(f"{cable['id']}.{p}", start, end, series*cable["length_m"]))
            half = 1/(1j*omega*shunt*cable["length_m"]/2)
            elements.append(etn.ImpedanceBranch(f"{cable['id']}.{p}.c_send", start, etn.GROUND, half))
            elements.append(etn.ImpedanceBranch(f"{cable['id']}.{p}.c_receive", end, etn.GROUND, half))
    for unit in record["transformers"]:
        phases = ("A", "B", "C") if unit["phases"] == 3 else (unit["phase"],)
        rated = float(unit["kva"])*1e3/len(phases)
        base = phase_v**2/rated
        xr = X_OVER_R[unit["phases"]]
        z = float(unit["impedance_pct"])/100*base*complex(1, xr)/math.hypot(1, xr)
        secondary_phase_v = float(unit["secondary_v"])/(math.sqrt(3.) if unit["phases"] == 3 else 1.)
        magnetising = 1/(EXCITATION_PU/base*complex(.2, -math.sqrt(1-.04)))
        for p in phases:
            primary = bus(unit["at"], p)
            port = f"{unit['id']}.{p}"
            elements.append(etn.ImpedanceBranch(f"{unit['id']}.{p}.series", primary, port, z))
            elements.append(etn.ImpedanceBranch(f"{unit['id']}.{p}.magnetising", primary, etn.GROUND, magnetising))
            ports.append({"name": port, "boundary": unit["id"], "scale": phase_v/secondary_phase_v})
    circuit = etn.ComplexTensorCircuit(lanes=1, branches=elements, sources=list(sources), stamps=stamps)
    return circuit, ports


def _torch(array):
    import torch
    return torch.as_tensor(array, dtype=torch.complex128)


def bake(record: dict):
    """The backbone reduced to its ports: (ports, Y) with Y the complex port admittance (n x n), in port order."""
    etn = _network()
    circuit, ports = build(record)
    law = etn.bake_linear_circuit("estate-mv-backbone", circuit, [p["name"] for p in ports])
    linear = law.linearize(None, None)
    offset = linear.current_offset_a.detach().numpy()[0]
    if np.any(np.abs(offset) > 0.):
        raise ValueError("The backbone holds no source of its own: its sources are its boundaries")
    return ports, linear.admittance_s.detach().numpy()[0]


#: A closed recloser pole's conductance and the floor every port keeps to ground (Electrofluid's GMIN), siemens.
CLOSED_S = 1e6
GMIN_S = 1e-12


def port_system(y_port: np.ndarray, ports: list, nortons: dict, recloser_closed: bool):
    """The port equations the backbone row solves: Y V = I, with each boundary's Norton (admittance, current, in
    its own winding's units, current positive into the backbone) stamped at its ports, referred by the turns ratio."""
    y = np.array(y_port, complex)
    current = np.zeros(len(ports), complex)
    for k, port in enumerate(ports):
        if port["boundary"] != "city":
            y[k, k] += GMIN_S
        admittance, injected = nortons.get(port["name"], (0j, 0j))
        n = port["scale"]
        y[k, k] += admittance/n**2
        current[k] += injected/n
    if recloser_closed:
        for p in "ABC":
            a = next(k for k, q in enumerate(ports) if q["name"] == f"svc.{p}")
            b = next(k for k, q in enumerate(ports) if q["name"] == f"p1.{p}")
            y[a, a] += CLOSED_S
            y[b, b] += CLOSED_S
            y[a, b] -= CLOSED_S
            y[b, a] -= CLOSED_S
    return y, current


def write_package(record: dict, directory, *, compile_solver=True) -> Path:
    """The backbone row's package: its baked port admittance, its ports, and its compiled native port solve.

    Text, one fact a line, read once when the house boots:
      estate-mv-backbone-v1
      hz <hz>
      port <index> <name> <boundary> <scale>
      y <row> <col> <re> <im>          every nonzero entry of the port admittance
      solver <dll> <entry>              the native solve (electrical_llvm), Y V = I on the real block form; the
                                        library's path is relative to the package's folder
      buffer <slot> <name> <doubles>    its buffers in call order
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    ports, y = bake(record)
    lines = ["estate-mv-backbone-v1", f"hz {float(record.get('hz', HZ))!r}"]
    lines += [f"port {k} {p['name']} {p['boundary']} {float(p['scale'])!r}" for k, p in enumerate(ports)]
    for (i, j), value in np.ndenumerate(y):
        if value != 0:
            lines.append(f"y {i} {j} {float(value.real)!r} {float(value.imag)!r}")
    # The solve depends only on the port count: a package already holding a compiled solve for these ports keeps it.
    path = directory/"mv_backbone.txt"
    kept = []
    if compile_solver and path.is_file():
        old = path.read_text(encoding="utf-8").splitlines()
        same = [l for l in old if l.startswith("port ")] == [l for l in lines if l.startswith("port ")]
        solver_line = next((l for l in old if l.startswith("solver ")), None)
        if same and solver_line and (directory/solver_line.split()[1]).is_file():
            kept = [l for l in old if l.startswith(("solver ", "buffer "))]
    if kept:
        lines += kept
    elif compile_solver:
        solver = native_solver(len(ports), directory/"solver")
        artifact = solver.artifact
        names = {value: name for name, value in solver.input_value_ids.items()}
        if artifact.extent_order:
            raise ValueError(f"The backbone solve takes extents {artifact.extent_order!r}; its buffers are fixed")
        library = Path(artifact.library_path).resolve().relative_to(directory.resolve()).as_posix()
        lines.append(f"solver {library} {artifact.name}")
        real = 2*len(ports)
        size = {"matrix": real*real, "pivot_rows": real*real, "pivot_magnitudes": real*real}
        for slot, value in enumerate(artifact.buffer_order):
            name = names[value]
            lines.append(f"buffer {slot} {name} {size.get(name, real)}")
    path.write_text("\n".join(lines)+"\n", encoding="utf-8")
    return path


def native_solver(nodes: int, directory):
    """Turing's compiled complex nodal solve (electrical_llvm) for `nodes` complex ports, one lane."""
    turing = Path(__file__).resolve().parents[1]/"turing"
    for parent in Path(__file__).resolve().parents:
        if (parent/"turing"/"src"/"compiler"/"electrical_llvm.py").is_file():
            turing = parent/"turing"
            break
    if str(turing) not in sys.path:
        sys.path.insert(0, str(turing))
    from src.compiler.electrical_llvm import compile_complex_nodal_solver
    return compile_complex_nodal_solver(directory, lanes=1, nodes=nodes, name="estate_mv_backbone_solve")
