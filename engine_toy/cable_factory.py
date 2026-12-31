"""The cable factory: a cable is made from a spec, and the spec is the cable.

A `CableSpec` names its conductors (gauge, colour), its route (the
waypoints a run is laid along), its two `End`s (what is crimped or moulded
on: a post clamp, a ring lug, a connector's contact) and its `Inline`
parts (a fuse holder, a choke, a pad: each sits on the run and adds a node
to it). `build` turns a spec into a `Cable`: its parts (the mesh) and its
schema, the record a solver or a drawing reads: each conductor's length
and copper resistance, each end's connector and the port it lands on,
each inline part's element and the nodes either side of it.

A `Harness` is a set of cables made together as one assembly (they share a
connector, as a battery harness's two leads share their SB50 housing),
with its own schema: its nets (which ports one conductor joins) and its
elements as a circuit's resistors.

PROTOTYPE: Python objects carrying the cable schema; the schema, not the
code, is what a later nodus form reads.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

import connector_bin as cbin
from light_table_parts import _machine

def optical_fifo(*, latest=False):
    """A snapshot occupies one replaceable Nodus slot. Ordered traffic keeps every delta."""
    return {"slots": 1, "keep": 1} if latest else {"slots": 4, "keep": 0}


def optical_plug(identity, at, axis, up, fifo):
    """A violet cuff on both LC boots identifies a latest-only fiber at either end."""
    parts = cbin.lc_plug(identity, at, axis, up, duplex=True)
    if fifo == optical_fifo(latest=True):
        a, _, v = cbin._frame(axis, up)
        for suffix, offset in (("", -.003125), (".b", .003125)):
            parts.append(cbin._lathe(f"{identity}{suffix}.fifo_band", np.asarray(at) + v * offset, a,
                [[.018, .0018], [.018, .00222], [.021, .00207], [.021, .00164]],
                "cable-band-violet", segments=16))
    return parts


#: AWG: conductor diameter (m), copper resistance (ohm/m at 20 C), the
#: outer radius over its insulation (m) of a battery or hookup cable
AWG = {0: (0.008252, 0.0003224, 0.0068), 2: (0.006544, 0.0005127, 0.0058), 4: (0.005189, 0.0008152, 0.0050),
       6: (0.004115, 0.001296, 0.0045), 8: (0.003264, 0.002061, 0.0036), 10: (0.002588, 0.003277, 0.0029),
       12: (0.002053, 0.005211, 0.0024), 14: (0.001628, 0.008286, 0.0020), 16: (0.001291, 0.01317, 0.0017),
       18: (0.001024, 0.02095, 0.0014), 22: (0.000644, 0.05296, 0.0009),
       24: (0.000511, 0.08420, 0.0030),      # 24: a data cable's four pairs, its outer radius the jacket's (Cat 6)
       26: (0.000405, 0.1339, 0.00065)}      # 26: a jumper's stranded hookup wire in its PVC jacket
#: a bolted or crimped joint's contact resistance (ohm): a post clamp on a
#: clean post, a crimp, an Anderson contact's spring face
CONTACT_OHM = {"post-clamp": 0.00020, "ring-lug": 0.00010, "sb50-contact": 0.00030, "crimp": 0.00005,
               "rj45-plug": 0.020, "dupont-female": 0.010, "dupont-male": 0.010, "ferrule": 0.0005, "de9-plug": 0.010, "da15-plug": 0.010,
               "din5-plug": 0.010, "db25-plug": 0.010, "bnc-plug": 0.005, "breakout-boot": 0.0,
               "smpte-304m-plug": 0.005}
#: a multicore's jacket (m, outer radius): a DB-25 snake's 25 x 26 AWG under foil; a breakout tail's RG-174
JACKET_M = {"db25-snake": 0.0045, "rg174": 0.00140, "smpte-311m": cbin.SMPTE_311M_JACKET_M}
#: an inline part's resistance (ohm): a MIDI fuse by rating (its strip)
MIDI_FUSE_OHM = {30: 0.0024, 40: 0.0017, 60: 0.0011, 80: 0.0008, 100: 0.0006, 125: 0.0005}
#: insulation colours as catalogue materials
COLOURS = {"red": "cable-band-red", "black": "cable-band-black", "grey": "pvc-grey-light",
           "blue": "cable-band-blue", "yellow": "cable-band-yellow", "green": "cable-band-green",
           "white": "cable-band-white", "orange": "cable-band-orange"}
#: a cable's minimum bend radius, in outer radii (a multi-strand battery cable)
BEND_RADII = 5.0


@dataclass
class End:
    """What is on one end of a run. kind: "post-clamp" (on a battery post at `at`, the clamp's barrel aiming
    `toward`), "ring-lug" (on a stud at `at`, its tongue along `toward`), "sb50-contact" (one contact of an
    SB50 housing the harness makes, the wire leaving at `at` along `toward`). `port`: the port the end lands on
    (a machine's port identity, or a harness connector's contact)."""
    kind: str
    at: tuple
    toward: tuple
    port: str
    polarity: str = "+"
    # "rj45-plug": an 8P8C plug in the modular jack whose mouth is at `at`, `toward` out of the jack
    # "de9-plug": a DE-9 on the cable mated with the panel D-sub whose mouth is at `at`, `toward` out of it;
    # `gender` the cable's (the panel's opposite)
    # "din5-plug": a 5-pin 180-degree DIN plug in the DIN socket whose mouth is at `at`, `toward` out of it
    # "db25-plug": a DB-25 on the cable mated with the panel D-sub whose mouth is at `at`, `toward` out of it
    # "bnc-plug": a BNC plug in the jack whose face is at `at`, `toward` out of the panel
    # "smpte-304m-plug": a SMPTE 304M plug over the receptacle whose shell mouth is at `at`, `toward` out of it;
    # `gender` the cable end's (female at the camera, male at the CCU)
    # "breakout-boot": where a multicore splits into tails: a moulded boot at `at`, the wires leaving `toward`
    gender: str = "male"
    service_port: str | None = None  # Placed socket identity when the net has a local name.


@dataclass
class Conductor:
    name: str
    gauge: int
    colour: str


@dataclass
class Inline:
    """A part on the run, `along` the fraction of the run's length it sits at (it replaces that stretch).
    kind: "midi-fuse" (rating: amps), "bnc-barrel" (a union: two BNC males joined by a female-female barrel),
    "bnc-pad" (an inline 50-ohm T attenuator; rating: its dB), "ferrite" (a clamp-on choke round the jacket; it
    does not cut the run, but its node marks where the common-mode impedance sits). Every inline adds a node."""
    kind: str
    along: float
    rating: float = 60


@dataclass
class CableSpec:
    name: str
    conductor: Conductor
    ends: tuple                      # (End, End)
    route: list = field(default_factory=list)   # waypoints between the ends
    inlines: list = field(default_factory=list)
    jacket_m: float = 0.0            # a multicore's outer radius (0: the conductor's own, AWG)
    in_view: bool | None = None      # None keeps the usual part visibility policy


@dataclass
class Cable:
    spec: CableSpec
    parts: list
    schema: dict


def _fillet(points, radius, steps=5):
    """A polyline with each inner corner rounded on an arc of `radius` (the cable's bend)."""
    pts = [np.asarray(p, float) for p in points]
    out = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, w = b - a, c - b
        la, lc = np.linalg.norm(u), np.linalg.norm(w)
        if la < 1e-9 or lc < 1e-9:
            continue
        u, w = u / la, w / lc
        cos = float(np.clip(u @ w, -1.0, 1.0))
        if cos > 0.9999:
            out.append(b)
            continue
        half = 0.5 * np.arccos(cos)
        cut = min(radius * np.tan(half), 0.45 * la, 0.45 * lc)
        p0, p1 = b - u * cut, b + w * cut
        for t in np.linspace(0.0, 1.0, steps):
            q = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * b + t ** 2 * p1   # a quadratic through the corner
            out.append(q)
    out.append(pts[-1])
    return out


def _point_at(path, fraction):
    """`path` with a point inserted at `fraction` of its length (or the inner point already there) -> (path,
    the point's index); kept off the two end points."""
    pts = [np.asarray(p, float) for p in path]
    seg = [float(np.linalg.norm(b - a)) for a, b in zip(pts, pts[1:])]
    goal, run = min(max(fraction, 0.02), 0.98) * sum(seg), 0.0
    for k, L in enumerate(seg):
        if run + L >= goal and L > 0:
            t = (goal - run) / L
            if t < 1e-3 and k > 0:
                return pts, k
            if t > 1 - 1e-3 and k + 1 < len(pts) - 1:
                return pts, k + 1
            return pts[:k + 1] + [pts[k] + (pts[k + 1] - pts[k]) * t] + pts[k + 1:], k + 1
        run += L
    return pts, len(pts) - 2


def _length(points):
    return float(sum(np.linalg.norm(np.asarray(b) - np.asarray(a)) for a, b in zip(points, points[1:])))


def _end(identity, end: End, gauge):
    """The end's parts and where the wire leaves it (point, direction)."""
    if end.kind == "post-clamp":
        parts, exit_at, exit_dir = cbin.post_clamp(identity, end.at, end.polarity, end.toward, gauge_awg=gauge)
        return parts, exit_at, exit_dir
    if end.kind == "ring-lug":
        a = np.asarray(end.toward, float) - np.asarray(end.at, float)
        a /= np.linalg.norm(a)
        parts = cbin.ring_terminal(identity, end.at, a, (0.0, 1.0, 0.0), gauge="12-10", stud="1/4")
        return parts, np.asarray(end.at, float) + a * 0.030, a
    if end.kind == "rj45-plug":                         # a plug in a modular jack whose mouth is at `at`
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        up = (0.0, 1.0, 0.0) if abs(a[1]) < 0.9 else (0.0, 0.0, 1.0)
        nose = np.asarray(end.at, float) - a * 0.015       # most of the plug inside the jack
        parts = cbin.modular_plug(identity, nose, a, up, positions=8, boot="grey")
        return parts, nose + a * (cbin.MODULAR_LENGTH + 0.016), a
    if end.kind in ("dupont-female", "dupont-male"):     # a 0.1" crimp housing, its mouth at `at` along -toward
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        parts = dupont(identity, end.at, a, male=end.kind == "dupont-male")
        return parts, np.asarray(end.at, float) + a * DUPONT_LENGTH, a
    if end.kind == "ferrule":                           # a bootlace ferrule, its tip at `at`
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        parts = ferrule(identity, end.at, a)
        return parts, np.asarray(end.at, float) + a * FERRULE_LENGTH, a
    if end.kind == "de9-plug":                          # mated face to face with a panel D-sub
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        up = (0.0, 1.0, 0.0) if abs(a[1]) < 0.9 else (0.0, 0.0, 1.0)
        parts = cbin.dsub(identity, end.at, a, up, shell="E", gender=end.gender, mount="cable")
        relief = next(p for p in parts if p.identity.endswith(".strain_relief"))
        return parts, np.asarray(relief.position, float) + a * 0.015, a
    if end.kind == "da15-plug":                         # a DA-15 (the four-track LINK) mated with a panel DA-15
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        up = (0.0, 1.0, 0.0) if abs(a[1]) < 0.9 else (0.0, 0.0, 1.0)
        parts = cbin.dsub(identity, end.at, a, up, shell="A", gender=end.gender, mount="cable")
        relief = next(p for p in parts if p.identity.endswith(".strain_relief"))
        return parts, np.asarray(relief.position, float) + a * 0.015, a
    if end.kind == "din5-plug":                         # a MIDI plug seated in a DIN socket's mouth
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        up = (0.0, 1.0, 0.0) if abs(a[1]) < 0.9 else (0.0, 0.0, 1.0)
        parts = cbin.din5_plug(identity, end.at, a, up, jacket=end.polarity or "black")
        return parts, np.asarray(end.at, float) + a * cbin.DIN5_PLUG_LENGTH, a
    if end.kind == "db25-plug":                         # mated face to face with a panel DB-25
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        up = (0.0, 1.0, 0.0) if abs(a[1]) < 0.9 else (0.0, 0.0, 1.0)
        parts = cbin.dsub(identity, end.at, a, up, shell="B", gender=end.gender, mount="cable")
        relief = next(p for p in parts if p.identity.endswith(".strain_relief"))
        return parts, np.asarray(relief.position, float) + a * 0.015, a
    if end.kind == "bnc-plug":                          # a tail's BNC in a jack whose face is at `at`
        import cable_bake
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        parts = cable_bake.bnc_plug_parts(identity, end.at, a, JACKET_M["rg174"], connected_to=end.port)
        reach = max(float(np.dot(np.asarray(p.position, float) - np.asarray(end.at, float), a)) + max(p.half_extent_m)
                    for p in parts)
        return parts, np.asarray(end.at, float) + a * reach, a
    if end.kind == "smpte-304m-plug":                   # a hybrid plug over a SMPTE 304M receptacle
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        up = (0.0, 1.0, 0.0) if abs(a[1]) < 0.9 else (0.0, 0.0, 1.0)
        parts = cbin.smpte_304m_plug(identity, end.at, a, up, gender=end.gender)
        return parts, np.asarray(end.at, float) + a * (cbin.SMPTE_304M_PLUG_LENGTH - 0.0185), a
    if end.kind == "breakout-boot":                     # the moulded split a multicore's tails leave
        a = np.asarray(end.toward, float)
        a /= np.linalg.norm(a)
        boot = cbin._lathe(f"{identity}.boot", end.at, -a, [(0.0, 0.0), (0.0, 0.0062), (0.010, 0.0062),
                                                           (0.026, 0.0048), (0.030, 0.0)],
                           "black-nylon", role="breakout-boot")
        return [boot], np.asarray(end.at, float) + a * 0.002, a
    if end.kind == "sb50-contact":
        a = np.asarray(end.toward, float)
        return [], np.asarray(end.at, float), a / np.linalg.norm(a)
    raise ValueError(f"no end kind {end.kind!r}")


# ------------------------------------------------------------------------- jumpers
DUPONT_LENGTH = 0.014                                   # a 1-way 0.1" crimp housing
FERRULE_LENGTH = 0.012                                  # an insulated bootlace ferrule (8 mm pin, 4 mm collar)


def dupont(identity, at, toward, *, male=False):
    """A 1-way 0.1" (2.54 mm) crimp housing on a jumper's end: a square black shell, its mouth at `at` and the
    wire leaving along `toward`; a male end's gold pin standing 6 mm out of the mouth, a female end's socket
    open in it. Its contact crimped on the wire inside."""
    a = np.asarray(toward, float)
    u = np.cross(a, (0.0, 1.0, 0.0) if abs(a[1]) < 0.9 else (1.0, 0.0, 0.0))
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    axes = np.array([u, v, a])
    at = np.asarray(at, float)
    parts = [cbin._box(identity, tuple(at + a * 0.5 * DUPONT_LENGTH), (0.00127, 0.00127, 0.5 * DUPONT_LENGTH), axes,
                       "black-nylon", role="jumper-housing", jumper_end={"kind": "male" if male else "female",
                                                                         "pitch_mm": 2.54})]
    if male:
        parts.append(cbin._box(f"{identity}_pin", tuple(at - a * 0.003), (0.00032, 0.00032, 0.003), axes,
                               "gold-plate", role="jumper-pin"))
    else:
        parts.append(cbin._box(f"{identity}_mouth", tuple(at + a * 0.0002), (0.0005, 0.0005, 0.0003), axes,
                               "black_matte_paint", role="jumper-socket"))
    return parts


def ferrule(identity, at, toward, colour="red"):
    """An insulated bootlace ferrule: its tinned tube (what a screw terminal clamps), its coloured collar."""
    a = np.asarray(toward, float)
    return [cbin._lathe(identity, tuple(at), tuple(a), [(0.0, 0.0), (0.0, 0.0006), (0.008, 0.0006), (0.008, 0.0)],
                        "tinned-copper", role="ferrule", segments=12),
            cbin._lathe(f"{identity}_collar", tuple(np.asarray(at, float) + a * 0.008), tuple(a),
                        [(0.0, 0.0), (0.0, 0.0012), (0.004, 0.0010), (0.004, 0.0)], COLOURS.get(colour, "cable-band-red"),
                        role="ferrule", segments=12)]


def jumper(name, a_at, a_toward, b_at, b_toward, *, ends=("dupont-female", "dupont-female"), colour="red",
           gauge=26, route=(), a_port="", b_port=""):
    """A little jacketed jumper made to length: a short run of hookup wire with a 0.1" crimp housing (female or
    male) or a ferrule on each end. `a_toward`/`b_toward`: the way the wire leaves each end."""
    spec = CableSpec(name, Conductor("signal", gauge, colour),
                     (End(ends[0], tuple(a_at), tuple(a_toward), a_port or f"{name}:a"),
                      End(ends[1], tuple(b_at), tuple(b_toward), b_port or f"{name}:b")), list(route))
    return build(spec)


def midi_cable(name, a_at, a_toward, b_at, b_toward, *, route=(), jacket="black", a_port="", b_port=""):
    """A MIDI cable: a 5-pin DIN plug on each end of shielded twisted pair (pins 4 and 5 the current loop,
    pin 2 the shield, tied at the sending end only by the jacks it plugs into). `*_toward` out of each socket."""
    spec = CableSpec(name, Conductor("midi-loop", 24, jacket),
                     (End("din5-plug", tuple(a_at), tuple(a_toward), a_port or f"{name}:a", polarity=jacket),
                      End("din5-plug", tuple(b_at), tuple(b_toward), b_port or f"{name}:b", polarity=jacket)),
                     list(route))
    cable = build(spec)
    cable.schema.update(pins=dict(cbin.MIDI_PINOUT), conductors=2, shield=True, baud=31250,
                        loop_ma=5.0, signal="midi")
    return cable


def smpte_hybrid_cable(name, camera_at, camera_toward, ccu_at, ccu_toward, *, route=(), camera_port="",
                       ccu_port=""):
    """A SMPTE 311M camera cable: two single-mode fibres, two power and two control conductors under one jacket,
    a SMPTE 304M plug on each end (female on the camera's receptacle, male on the CCU's). `*_toward` out of each."""
    spec = CableSpec(name, Conductor("smpte-311m", 22, "black"),
                     (End("smpte-304m-plug", tuple(camera_at), tuple(camera_toward), camera_port or f"{name}:camera",
                          gender="female"),
                      End("smpte-304m-plug", tuple(ccu_at), tuple(ccu_toward), ccu_port or f"{name}:ccu",
                          gender="male")),
                     list(route), jacket_m=JACKET_M["smpte-311m"])
    cable = build(spec)
    cable.schema.update(standard="SMPTE 311M", connector="SMPTE 304M", fibres=("singlemode", "singlemode"),
                        contacts=list(cbin.SMPTE_304M_CONTACTS), transport_domain="optical-fifo",
                        fifo=optical_fifo())
    return cable


def db25_snake(name, a_at, a_toward, b_at, b_toward, *, route=(), a_port="", b_port="", pinout=None):
    """A DB-25 snake: a male DB-25 on each end of 25 x 26 AWG under a foil shield, wired pin to pin. `*_toward`
    out of each panel socket; `pinout` {pin: what it carries}, recorded."""
    spec = CableSpec(name, Conductor("multicore", 26, "grey"),
                     (End("db25-plug", tuple(a_at), tuple(a_toward), a_port or f"{name}:a", gender="male"),
                      End("db25-plug", tuple(b_at), tuple(b_toward), b_port or f"{name}:b", gender="male")),
                     list(route), jacket_m=JACKET_M["db25-snake"])
    cable = build(spec)
    cable.schema.update(conductors=25, shield="foil", wiring="pin to pin", pinout=dict(pinout or {}))
    return cable


def db25_breakout(name, plug_at, plug_toward, split_at, tails, *, trunk_route=(), plug_port="", pinout=None):
    """A DB-25 breakout: a male DB-25, a trunk of 25 x 26 AWG to a moulded boot at `split_at`, then a tail of
    RG-174 with a BNC plug for each signal pin, its shield the pin's ground. `tails`: [(pin, jack face, out of
    the jack, port)]; each tail leaves the boot toward its jack. A Harness: the trunk and each tail a cable."""
    split = np.asarray(split_at, float)
    into = split - np.asarray(plug_at, float)
    into /= np.linalg.norm(into)
    trunk = build(CableSpec(f"{name}.trunk", Conductor("multicore", 26, "black"),
                            (End("db25-plug", tuple(plug_at), tuple(plug_toward), plug_port or f"{name}:plug",
                                 gender="male"),
                             End("breakout-boot", tuple(split), tuple(-into), f"{name}:split")),
                            list(trunk_route), jacket_m=JACKET_M["db25-snake"]))
    trunk.schema.update(conductors=25, pinout=dict(pinout or {}))
    cables = [trunk]
    for pin, at, toward, port in tails:
        lead = np.asarray(at, float) + np.asarray(toward, float) * 0.06
        cable = build(CableSpec(f"{name}.pin_{pin}", Conductor("coax", 26, "black"),
                                (End("breakout-boot", tuple(split + into * 0.004), tuple(into), f"{name}:split"),
                                 End("bnc-plug", tuple(at), tuple(toward), port)),
                                [tuple(lead)], jacket_m=JACKET_M["rg174"]))
        cable.schema.update(pin=pin, carries=(pinout or {}).get(pin))
        cables.append(cable)
    return Harness(name, cables)


#: the jumper kit the factory preps for a bin: lengths (m), end pairs, colours in the rainbow order
JUMPER_KIT = {"lengths": (0.05, 0.10, 0.15, 0.20, 0.30),
              "ends": (("dupont-female", "dupont-female"), ("dupont-male", "dupont-female"),
                       ("dupont-male", "dupont-male"), ("ferrule", "dupont-female")),
              "colours": ("red", "orange", "yellow", "green", "blue", "white", "grey", "black")}


def jumper_kit(name="jumpers", *, per=2, origin=(0.0, 0.0, 0.0)):
    """A tray of loose jumpers the factory has prepped: `per` of each length, end pair and colour laid straight
    side by side (a bin's stock, or a bench's). A Harness (each jumper its own cable, none joined)."""
    o = np.asarray(origin, float)
    cables, k = [], 0
    for ends in JUMPER_KIT["ends"]:
        for length in JUMPER_KIT["lengths"]:
            for c in range(per):
                colour = JUMPER_KIT["colours"][k % len(JUMPER_KIT["colours"])]
                y = 0.0035 * k
                a = o + np.array([0.0, 0.0, y])
                b = a + np.array([length, 0.0, 0.0])
                cables.append(jumper(f"{name}.j{k}", tuple(a), (1.0, 0.0, 0.0), tuple(b), (-1.0, 0.0, 0.0),
                                     ends=ends, colour=colour))
                k += 1
    return Harness(name, cables)


#: a 50-ohm T pad's arms for its loss (dB -> series, shunt ohms): R1 = Z (k - 1) / (k + 1), R2 = 2 Z k / (k^2 - 1)
def pad_t(db, z=50.0):
    k = 10.0 ** (db / 20.0)
    return z * (k - 1.0) / (k + 1.0), 2.0 * z * k / (k * k - 1.0)


#: an inline body's length along the run (m)
INLINE_LENGTH = {"bnc-barrel": 0.050, "bnc-pad": 0.058, "ferrite": cbin.FERRITE_LENGTH}


def _inline_body(identity, inline, centre, along, cable_radius):
    """The drawing of a barrel, pad or ferrite on the run at `centre`, along `along` -> (parts, (where the run
    meets it on each side), the joint's contact ohms, its element without name and nodes)."""
    t = np.asarray(along, float) / float(np.linalg.norm(along))
    half = 0.5 * INLINE_LENGTH[inline.kind]
    a, b = centre - t * half, centre + t * half
    if inline.kind == "ferrite":
        # round the jacket: the run passes straight through, the clamp sits on it
        return (cbin.ferrite_clamp(identity, centre, t, cable_radius), (centre, centre), 0.0,
                {"kind": "FERRITE", "ohm": 0.0, "common_mode_ohm_100mhz": 150.0})
    # a barrel or a pad: two BNC plug bodies on the cable ends, the female-female body between them
    r = 0.0072
    body = [[0.0, 0.0], [0.0, 0.0065], [0.006, 0.0065], [0.006, r], [2 * half - 0.006, r], [2 * half - 0.006, 0.0065],
            [2 * half, 0.0065], [2 * half, 0.0]]
    parts = [cbin._lathe(identity, a, t, body, "nickel-plate", role="cable-inline", segments=28,
                         inline={"kind": inline.kind, "rating": inline.rating})]
    for k, (at, d) in enumerate(((a, -t), (b, t))):
        parts.append(cbin._lathe(f"{identity}.boot_{'a' if k == 0 else 'b'}", at, d,
                                 [[0.0, 0.0], [0.0, 0.0055], [0.012, 0.0045], [0.022, cable_radius + 0.0006],
                                  [0.022, 0.0]], "black_matte_paint", segments=20))
    if inline.kind == "bnc-pad":
        parts.append(cbin._lathe(f"{identity}.band", centre - t * 0.004, t,
                                 [[0.0, 0.0], [0.0, r + 0.0004], [0.008, r + 0.0004], [0.008, 0.0]],
                                 "cable-band-blue", segments=28))
        series, shunt = pad_t(inline.rating)
        return parts, (a - t * 0.022, b + t * 0.022), 2 * CONTACT_OHM["bnc-plug"], \
            {"kind": "PAD", "db": inline.rating, "z_ohm": 50.0, "series_ohm": series, "shunt_ohm": shunt}
    return parts, (a - t * 0.022, b + t * 0.022), 2 * CONTACT_OHM["bnc-plug"], {"kind": "R", "ohm": 0.003}


def build(spec: CableSpec) -> Cable:
    """The cable as made: its ends, the run between them filleted at its bend radius, its inline parts."""
    gauge = spec.conductor.gauge
    radius = spec.jacket_m or AWG[gauge][2]
    a_parts, a_at, a_dir = _end(f"{spec.name}.end_a", spec.ends[0], gauge)
    b_parts, b_at, b_dir = _end(f"{spec.name}.end_b", spec.ends[1], gauge)
    for end, parts, direction in zip(spec.ends,(a_parts,b_parts),(a_dir,b_dir),strict=True):
        if end.port and parts:
            parts[0].attributes.update(connected_to=end.service_port or end.port, direction=list(direction),
                                       service_connector=end.kind)
    # straight out of each end before it may bend (a short jumper: a quarter of the gap between its ends)
    lead = min(2.5 * BEND_RADII * radius, 0.25 * float(np.linalg.norm(b_at - a_at)) + 0.01)
    route = [a_at, a_at + a_dir * lead, *[np.asarray(p, float) for p in spec.route], b_at + b_dir * lead, b_at]
    path = _fillet(route, BEND_RADII * radius)
    parts = [*a_parts, *b_parts]
    material = COLOURS[spec.conductor.colour]
    elements = [{"name": f"{spec.name}.{spec.ends[0].kind}", "kind": "R",
                 "nodes": [spec.ends[0].port, f"{spec.name}:a"], "ohm": CONTACT_OHM[spec.ends[0].kind]}]
    runs, node, cut = [], f"{spec.name}:a", 0
    for k, inline in enumerate(sorted(spec.inlines, key=lambda i: i.along)):
        path, at = _point_at(path, inline.along)
        centre, along = path[at], path[at + 1] - path[at - 1]
        tag = {"midi-fuse": "fuse", "bnc-barrel": "barrel", "bnc-pad": "pad", "ferrite": "ferrite"}.get(inline.kind)
        if tag is None:
            raise ValueError(f"no inline kind {inline.kind!r}")
        out = f"{spec.name}:{tag}_{k}"
        if inline.kind == "midi-fuse":
            fparts, (stud_a, stud_b) = cbin.midi_fuse_holder(f"{spec.name}.fuse_{k}", centre, along,
                                                             amps=int(inline.rating))
            joint = 2 * CONTACT_OHM["ring-lug"]
            element = {"kind": "FUSE", "ohm": MIDI_FUSE_OHM[int(inline.rating)], "rating_a": inline.rating}
        else:
            fparts, (stud_a, stud_b), joint, element = _inline_body(f"{spec.name}.{tag}_{k}", inline, centre, along,
                                                                    radius)
        parts += fparts
        runs.append(path[cut:at] + [stud_a])
        elements.append({"name": f"{spec.name}.run_{len(runs) - 1}", "kind": "R", "nodes": [node, f"{out}.in"],
                         "ohm": AWG[gauge][1] * _length(runs[-1]) + joint})
        elements.append({"name": f"{spec.name}.{tag}_{k}", "nodes": [f"{out}.in", f"{out}.out"], **element})
        node = f"{out}.out"
        path, cut = [stud_b] + path[at + 1:], 0           # the rest of the run leaves the fuse's other stud
    runs.append(path[cut:])
    elements.append({"name": f"{spec.name}.run_{len(runs) - 1}", "kind": "R", "nodes": [node, f"{spec.name}:b"],
                     "ohm": AWG[gauge][1] * _length(runs[-1])})
    elements.append({"name": f"{spec.name}.{spec.ends[1].kind}", "kind": "R",
                     "nodes": [f"{spec.name}:b", spec.ends[1].port], "ohm": CONTACT_OHM[spec.ends[1].kind]})
    for k, run in enumerate(runs):
        parts.append(cbin._tube(f"{spec.name}.jacket_{k}", run, radius, material, role="cable-jacket", sides=14,
                                cable={"name": spec.name, "gauge_awg": gauge, "colour": spec.conductor.colour}))
    length = sum(_length(r) for r in runs)
    schema = {"name": spec.name, "conductor": {"name": spec.conductor.name, "gauge_awg": gauge,
                                               "colour": spec.conductor.colour},
              "length_m": length, "copper_ohm": AWG[gauge][1] * length,
              "ends": [{"kind": e.kind, "port": e.port, "polarity": e.polarity} for e in spec.ends],
              "inlines": [{"kind": i.kind, "rating": i.rating} for i in spec.inlines],
              "elements": elements}
    if spec.in_view is not None:
        schema["in_view"] = spec.in_view
        for part in parts:
            part.attributes["in_view"] = spec.in_view
    for part in parts:
        part.attributes["service_cable"] = spec.name
    return Cable(spec, parts, schema)


@dataclass
class Harness:
    """Cables made together: `connectors` the parts the harness itself carries (a shared housing), `cables`."""
    name: str
    cables: list
    connectors: list = field(default_factory=list)

    def machine(self, label):
        m = _machine(self.name, label, f"A harness of {len(self.cables)} cables.")
        m.parts = [*self.connectors, *(p for c in self.cables for p in c.parts)]
        for p in m.parts:
            p.attributes.setdefault("harness", self.name)
        if m.parts:                                    # the record rides the harness's first part into the bench
            m.parts[0].attributes["harness_schema"] = self.schema()
        return m

    def elements(self):
        return [e for c in self.cables for e in c.schema["elements"]]

    def schema(self):
        return {"name": self.name, "cables": [c.schema for c in self.cables],
                "nets": nets(self.elements())}

    def resistance(self, a, b):
        """The resistance between ports `a` and `b` along the harness's elements in series (a path search: a
        harness is a tree of series runs)."""
        graph = {}
        for e in self.elements():
            x, y = e["nodes"]
            graph.setdefault(x, []).append((y, e["ohm"]))
            graph.setdefault(y, []).append((x, e["ohm"]))
        stack, seen = [(a, 0.0)], {a}
        while stack:
            n, r = stack.pop()
            if n == b:
                return r
            for m, ohm in graph.get(n, ()):
                if m not in seen:
                    seen.add(m)
                    stack.append((m, r + ohm))
        raise ValueError(f"{self.name}: no path {a} to {b}")


def nets(elements):
    """The ports each element's nodes join, as nets: an element's two nodes are distinct nets (it is a
    resistor between them); a node named by two elements is one net."""
    out = {}
    for e in elements:
        for n in e["nodes"]:
            out.setdefault(n, []).append(e["name"])
    return out


def demo_tray(name="cable-tray"):
    """A tray of manufactured cables, each with its node graph in its schema: a padded BNC lead with a ferrite,
    a BNC extension joined by a barrel, a fused 4 AWG battery lead."""
    from light_table_parts import _machine
    m = _machine(name, "Cable tray", "Cables as the factory makes them, laid out with their inline parts.")
    m.parts.append(cbin._box(f"{name}.tray", (0.0, -0.002, 0.0), (0.36, 0.002, 0.22),
                             ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), "aluminium", role="structure"))
    y = 0.008
    coax = Conductor("RG-58", 22, "black")
    specs = [
        CableSpec(f"{name}.padded", coax,
                  (End("bnc-plug", (-0.30, y, -0.15), (-1.0, 0.0, 0.0), "a"),
                   End("bnc-plug", (0.30, y, -0.15), (1.0, 0.0, 0.0), "b")),
                  inlines=[Inline("bnc-pad", 0.3, 20.0), Inline("ferrite", 0.75)], jacket_m=0.0025),
        CableSpec(f"{name}.extension", coax,
                  (End("bnc-plug", (-0.30, y, -0.02), (-1.0, 0.0, 0.0), "a"),
                   End("bnc-plug", (0.30, y, -0.02), (1.0, 0.0, 0.0), "b")),
                  inlines=[Inline("bnc-barrel", 0.5)], jacket_m=0.0025),
        CableSpec(f"{name}.battery_lead", Conductor("10 AWG", 10, "red"),
                  (End("ring-lug", (-0.30, y, 0.13), (1.0, 0.0, 0.0), "a"),
                   End("ring-lug", (0.30, y, 0.13), (-1.0, 0.0, 0.0), "b")),
                  inlines=[Inline("midi-fuse", 0.5, 30)]),
    ]
    cables = [build(s) for s in specs]
    for c in cables:
        m.parts += c.parts
    m.document = {"cables": [c.schema for c in cables]}
    return m


CABLE_FACTORY_PARTS = {"cable-tray": demo_tray}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

# the cable families the house lays, by the object classes its cables are named under; the winder cuts them.
# family: (classes, wire lot it is cut from, nominal length in metres)
WINDER_FEED_M_S = 1.0         # the straightener's wire feed (fabricator.winder: roller feed into the cut-strip head)
WINDER_STRIP_S = 1.5          # one end's cut, strip and park, twice per piece (the head's strip_mm: 6 in fabricator.winder)
#: the winder's spool bar (fabricator.SPOOLS): six 22 AWG and two 24 AWG hook-up spools, 305 m (1000 ft) a spool
SPOOL_M = 305.0
WIRE_LOTS = {"wire-spool-1": 6 * SPOOL_M, "wire-spool-2": 2 * SPOOL_M}     # 22 AWG, 24 AWG: metres
#: the power and heavy loadouts' wire (fabricator.LOADOUTS), stranded THHN on its spools: 500 ft (152 m) of 14 to 10
#: AWG, 250 ft (76 m) of 8 AWG; two colours each
WIRE_LOTS.update({"wire-awg14-1": 2 * 152.0, "wire-awg12-1": 4 * 152.0, "wire-awg10-1": 2 * 152.0,
                  "wire-awg8-1": 2 * 76.0})
#: the gauge each lot is, and the loadout that puts it on the bar
LOT_GAUGE = {"wire-spool-1": (22, "hook-up"), "wire-spool-2": (24, "hook-up"), "wire-awg14-1": (14, "power"),
             "wire-awg12-1": (12, "power"), "wire-awg10-1": (10, "heavy"), "wire-awg8-1": (8, "heavy")}
FAMILIES = {"power-cord": (("cord_*",), "wire-spool-1", 1.8), "network-cable": (("net_*",), "wire-spool-2", 2.0),
            "patch-cable": (("patch_*",), "wire-spool-2", 0.5), "earth-strap": (("earth_strap_*",), "wire-spool-1", 0.3),
            "link-cable": (("link_*",), "wire-spool-2", 1.0), "video-cable": (("dvi", "*_dvi"), "wire-spool-2", 1.8),
            "earth-bond": (("earth_bond",), "wire-spool-1", 0.5), "machine-harness": (("harness",), "wire-spool-1", 1.5),
            "projection-cable": (("projection_cable", "live_projection_cable"), "wire-spool-2", 3.0),
            # higher current: an appliance feed and panel tails on 12 AWG (20 A), a 10 AWG lead (30 A), an 8 AWG
            # battery or inverter cable (40-50 A); the winder takes the power or heavy loadout for them
            "appliance-feed": (("feed_*",), "wire-awg12-1", 2.0), "panel-tail": (("tail_*",), "wire-awg14-1", 0.6),
            "high-current-lead": (("hc_lead_*",), "wire-awg10-1", 1.2),
            "battery-cable": (("battery_cable_*",), "wire-awg8-1", 0.8)}
for _lot, _metres in WIRE_LOTS.items():
    manufacture.declare_stock("winder", _lot, _metres)
for _family, (_classes, _lot, _spool_m) in FAMILIES.items():
    manufacture.declare(f"cable/{_family}", make="Studio", model=_family, version="1", lot=_lot, batch="0",
                        classes=_classes, made_by=manufacture.FABRICATOR["winder"])
    # the winder draws the cable's length of wire (an order's cost, in metres) from the lot it winds from, and takes the
    # feed time of that length and the two ends' strips
    manufacture.declare_recipe("winder", f"cable/{_family}", cost_lane=_lot, seconds=_spool_m / WINDER_FEED_M_S + 2 * WINDER_STRIP_S)
# building wire is bought by the reel
manufacture.declare("cable/nm-b", make=manufacture.SUPPLIER, model="nm-b-cable", version="1", lot="reel-1", batch="0",
                    classes=("nm-b",), source="purchased")
