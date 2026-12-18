"""Connectors as classes: what each one is, what it mates with, what it is
rated for, and how it is built on each kind of mount.

Every connector the parts bin draws (connector_bin) is declared here once,
by family, gender and mount, so that a machine places a connector by asking
for it (`find("BNC", "female", "panel")`) rather than by calling a drawing
routine, and a cable or a lead is put together from parts that are checked
to mate (`mates`, `extension`, `y_lead`).

Mounts:
  * "cable"  a plug on a cable (the usual male end of a lead);
  * "inline" a socket on a cable: the far end of an extension, the tails
             of a Y lead (a female on a cable);
  * "panel"  through a faceplate, held by its nut, flange or screws;
  * "pcb"    soldered to a board behind the faceplate, only its mouth
             showing through a punched hole.

Axes: a part on a cable takes `at` at its mating face and `axis` running
back into its cable; a panel or board part takes `at` on the panel's front
face and `axis` the panel's outward normal.

Ratings are the typical published figures for the common part of each
family (a manufacturer's own part may differ); `None` where a figure does
not apply. They are data for a law to read, nothing here enforces them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import connector_bin as cbin
import lab_instrument as lab

MOUNTS = ("cable", "inline", "panel", "pcb")


@dataclass(frozen=True)
class ConnectorSpec:
    family: str                      # the mating family: two parts mate only within one
    gender: str                      # "male" (pins, plug), "female" (sockets, jack) or "hermaphroditic"
    mount: str                       # one of MOUNTS
    contacts: int                    # conductors carried (a coax's centre and shield: 2)
    medium: str = "electrical"       # or "optical"
    ratings: dict = field(default_factory=dict)
    build: Callable | None = None    # build(identity, at, axis, up) -> [MachinePart]
    variant: str = ""                # what tells it from its siblings (poles, shell, fibre)
    simple_build: Callable | None = None  # a hand-made simple version, where the rule's is not the best

    @property
    def key(self):
        return (self.family, self.gender, self.mount, self.variant)

    def parts(self, identity, at, axis, up=(0.0, 1.0, 0.0), *, detail="full"):
        """The connector's parts: `detail` "full" (every turned edge, pin and
        lug: near, uncased views) or "simple" (its envelope and mating face
        only: far views, closed cabinets, crowds of cables)."""
        if self.build is None:
            raise ValueError(f"{self.family} {self.gender} on a {self.mount} has no drawing yet")
        if detail == "simple" and self.simple_build is not None:
            return self.simple_build(identity, at, axis, up)
        parts = self.build(identity, at, axis, up)
        if detail == "simple":
            return simplify(parts, self.simple_keep)
        if detail != "full":
            raise ValueError(f"detail is full or simple, not {detail!r}")
        return parts

    @property
    def simple_keep(self):
        return SIMPLE_KEEP.get(self.family, ())


REGISTRY: list[ConnectorSpec] = []

#: a part smaller than this (its largest half extent) is dress a simple
#: version leaves out: pins, lugs, cups, keys, latches, fibres
SIMPLE_DROP_M = 0.0016
#: parts a family's simple version keeps however small (named by the
#: suffix after the connector's own identity): what tells it from its
#: neighbours at a distance
SIMPLE_KEEP = {"TOSLINK": ("lens",), "RCA": ("insulator",), "BNC": ("dielectric",),
               "modular-8P": ("mouth", "mouth_front", "led_l", "led_r"),
               "modular-6P": ("mouth", "mouth_front"), "LC": ("ferrule",), "SC": ("ferrule", "port"),
               "ST": ("ferrule",), "DIN-5": ("insulator", "insert", "collar"),
               "IBM-DC": ("nose", "tongue", "contact")}


def _envelope(profile):
    """A turned profile's outside only: its back face, its widest station,
    its front face, and a mouth kept as a shallow bore: 4 to 8 points."""
    zs = [q[0] for q in profile]
    z0, z1 = min(zs), max(zs)
    r0 = max(q[1] for q in profile if abs(q[0] - z0) < 1e-9)
    r1 = max(q[1] for q in profile if abs(q[0] - z1) < 1e-9)
    zm, rm = max(profile, key=lambda q: q[1])
    out = [[z0, 0.0], [z0, r0]]
    if z0 + 1e-9 < zm < z1 - 1e-9 and rm > max(r0, r1) + 1e-6:
        out.append([zm, rm])
    elif rm > max(r0, r1) + 1e-6:                             # widest at an end: a straight barrel
        out = [[z0, 0.0], [z0, rm]]
        r1 = rm if abs(zm - z1) < 1e-9 else r1
    out += [[z1, r1], [z1, 0.0]]
    # a mouth (a bore open at an end face) stays, shallow: it is what says
    # socket rather than plug from across a room
    for z_end, r_end, inward in ((z1, r1, -1.0), (z0, r0, 1.0)):
        rb = [q[1] for q in profile if abs(q[0] - z_end) < 1e-9 and 1e-6 < q[1] < 0.85 * max(r_end, rm)]
        if rb and max(r_end, rm) > 0.0015:
            b, deep = min(rb), min(0.002, 0.4 * (z1 - z0))
            if z_end == z1:
                out = out[:-2] + [[z1, out[-2][1]], [z1, b], [z1 - deep, b], [z1 - deep, 0.0]]
            else:
                out = [[z0 + deep, 0.0], [z0 + deep, b], [z0, b]] + out[1:]
            break
    return out


def simplify(parts, keep=()):
    """A connector's simple version from its full one: the head part (it
    names the connector and carries its ports) and every part big enough
    to read from across a room, each drawn coarse: lathes in 10 facets
    (a hex stays 6), tubes in 4 sides, knurling and teeth smoothed; pins,
    lugs, cups and the like left out unless the family keeps them."""
    import copy
    head, out = parts[0].identity, []
    for k, p in enumerate(parts):
        tail = p.identity[len(head) + 1:] if p.identity.startswith(head + ".") else ""
        span = max(p.half_extent_m)
        at = p.attributes
        if at.get("shape") == "lathe":
            span = max(max(q[1] for q in at["lathe_profile_m"]),
                       0.5 * (max(q[0] for q in at["lathe_profile_m"]) - min(q[0] for q in at["lathe_profile_m"])))
        if k and span < SIMPLE_DROP_M and not any(tail.startswith(x) for x in keep):
            continue
        q = copy.deepcopy(p)
        a = q.attributes
        if a.get("shape") == "lathe":
            if a.get("lathe_segments", 40) > 6:
                a["lathe_segments"] = 10
            a.pop("lathe_lobes", None)
            a["lathe_profile_m"] = _envelope(a["lathe_profile_m"])
        if a.get("shape") == "swept-tube":
            pts = a["sweep_points_m"]
            idx = sorted({0, len(pts) - 1, *range(0, len(pts), max(1, len(pts) // 4))})
            a["sweep_points_m"] = [pts[i] for i in idx]
            a["sweep_sides"] = 4
        if a.get("shape") == "folded-sheet" and len(a["sheet_path_m"]) > 6:
            path = a["sheet_path_m"]                              # the corners' middle points only
            a["sheet_path_m"] = [path[i] for i in range(2, len(path) - 1, 5)] + [path[2]]
        a["detail"] = "simple"
        out.append(q)
    return out


def declare(family, gender, mount, contacts, build, *, medium="electrical", variant="", simple=None, **ratings):
    if mount not in MOUNTS:
        raise ValueError(f"mount {mount!r} is not one of {MOUNTS}")
    spec = ConnectorSpec(family, gender, mount, contacts, medium, dict(ratings), build, variant, simple)
    REGISTRY.append(spec)
    return spec


def find(family, gender, mount, variant=None):
    """The one declared connector; `variant` narrows a family that has several
    (poles, shells, fibre types); without it, the first declared."""
    hits = [s for s in REGISTRY if (s.family, s.gender, s.mount) == (family, gender, mount)
            and (variant is None or s.variant == variant)]
    if not hits:
        raise KeyError(f"no {gender} {family} on a {mount}" + (f" ({variant})" if variant else ""))
    return hits[0]


def families():
    return sorted({s.family for s in REGISTRY})


def mates(a: ConnectorSpec, b: ConnectorSpec) -> bool:
    """Whether `a` and `b` go together: one family, opposite genders, and
    the same contact layout where the family has several (a D-sub's shell
    and density, a Molex housing's rows and columns). A phone plug mates a
    jack of any pole count, as it does on a bench (a TS plug in a TRS jack
    shorts its ring to sleeve: it fits, which is all this says)."""
    if a.family != b.family:
        return False
    if a.gender == "hermaphroditic" or b.gender == "hermaphroditic":   # any two mate, one turned over
        return a.gender == b.gender and a.variant == b.variant
    if a.gender == b.gender:
        return False
    if a.family.startswith("phone-"):
        return True
    return a.variant == b.variant


def extension(family, variant=None):
    """An extension lead: a plug on one end, an inline socket on the other."""
    m, f = find(family, "male", "cable", variant), find(family, "female", "inline", variant)
    assert mates(m, f) or m.family.startswith("phone-")
    return {"kind": "extension", "ends": [m, f]}


def y_lead(family, variant=None, *, split="female"):
    """A Y lead: one plug and two inline sockets (`split` "female", the usual
    splitter) or one inline socket and two plugs ("male", a combiner)."""
    m, f = find(family, "male", "cable", variant), find(family, "female", "inline", variant)
    ends = [m, f, f] if split == "female" else [f, m, m]
    return {"kind": "y-lead", "ends": ends, "split": split}


# ---------------------------------------------------------------------
#  THE DECLARATIONS
# ---------------------------------------------------------------------
def _bnc_panel_simple(identity, at, axis, up):
    """The bench's own simple panel BNC (lab_instrument's drum), `axis` its
    face normal."""
    import numpy as np
    n = np.asarray(axis, float)
    host, _, name = identity.rpartition(".")
    out = lab.bnc_jack(host or identity, name, *map(float, at), tuple(n.tolist()), label="IN", carries="signal",
                       flow="in")
    parts = out[0] if isinstance(out, tuple) else out
    return list(parts) if isinstance(parts, (list, tuple)) else [parts]


def _bnc_plug(identity, at, axis, up):
    import cable_bake as cb
    return cb.bnc_plug_parts(identity, at, axis, cb.CABLES["RG-58"]["radius"], connected_to=None)


_BNC = dict(impedance_ohm=50.0, voltage_v=500.0, current_a=None, bandwidth_hz=4e9, cycles=500)
declare("BNC", "male", "cable", 2, _bnc_plug, **_BNC)
declare("BNC", "female", "inline", 2, lambda n, at, ax, up: cbin.bnc_cable_jack(n, at, ax), **_BNC)
declare("BNC", "female", "panel", 2, lambda n, at, ax, up: cbin.bnc_panel_jack(n, at, ax, up),
        simple=_bnc_panel_simple, **_BNC)
declare("BNC", "female", "pcb", 2, lambda n, at, ax, up: cbin.bnc_pcb_jack(n, at, ax, up), **_BNC)

for _size, _cur in (("1/4", 5.0), ("3.5mm", 1.0)):
    for _poles in (2, 3):
        _v = f"{'TS' if _poles == 2 else 'TRS'}"
        _r = dict(current_a=_cur, voltage_v=30.0 if _size == "3.5mm" else 100.0, impedance_ohm=None,
                  cycles=5000 if _size == "3.5mm" else 10000)
        declare(f"phone-{_size}", "male", "cable", _poles,
                lambda n, at, ax, up, s=_size, p=_poles: cbin.phone_plug(n, at, ax, size=s, poles=p), variant=_v, **_r)
        declare(f"phone-{_size}", "female", "inline", _poles,
                lambda n, at, ax, up, s=_size, p=_poles: cbin.phone_cable_jack(n, at, ax, size=s, poles=p),
                variant=_v, **_r)
        declare(f"phone-{_size}", "female", "panel", _poles,
                lambda n, at, ax, up, s=_size, p=_poles: cbin.phone_jack(n, at, ax, size=s, poles=p), variant=_v, **_r)
        declare(f"phone-{_size}", "female", "pcb", _poles,
                lambda n, at, ax, up, s=_size, p=_poles: cbin.phone_pcb_jack(n, at, ax, up, size=s, poles=p),
                variant=_v, **_r)

_RCA = dict(current_a=2.0, voltage_v=50.0, impedance_ohm=75.0, cycles=5000)
declare("BNC-RCA", "adapter", "inline", 2, lambda n, at, ax, up: cbin.bnc_rca_adapter(n, at, ax), **_RCA)
declare("BNC-RCA", "adapter", "inline", 2, lambda n, at, ax, up: cbin.bnc_rca_adapter(n, at, ax, pad_db=20.0),
        variant="20 dB pad", **_RCA)
declare("ferrite", "clamp", "cable", 0, lambda n, at, ax, up: cbin.ferrite_clamp(n, at, ax, 0.0025),
        variant="RG-58")
#: a 5-pin 180 degree DIN (MIDI's): the contacts a MIDI lead wires are pins 4, 5 and 2 (MIDI_PINOUT)
_DIN = dict(volts_max=34.0, amps_max=2.0, midi_loop_ma=5.0, baud=31250, pinout=dict(cbin.MIDI_PINOUT))
declare("DIN-5", "male", "cable", 5, lambda n, at, ax, up: cbin.din5_plug(n, at, ax, up), variant="180", **_DIN)
declare("DIN-5", "female", "inline", 5, lambda n, at, ax, up: cbin.din5_cable_jack(n, at, ax, up), variant="180",
        **_DIN)
declare("DIN-5", "female", "panel", 5, lambda n, at, ax, up: cbin.din5_panel_jack(n, at, ax, up), variant="180",
        **_DIN)
declare("DIN-5", "female", "pcb", 5, lambda n, at, ax, up: cbin.din5_pcb_jack(n, at, ax, up), variant="180", **_DIN)
declare("RCA", "male", "cable", 2, lambda n, at, ax, up: cbin.rca_plug(n, at, ax), **_RCA)
declare("RCA", "female", "inline", 2, lambda n, at, ax, up: cbin.rca_cable_jack(n, at, ax), **_RCA)
declare("RCA", "female", "panel", 2, lambda n, at, ax, up: cbin.rca_jack(n, at, ax), **_RCA)
declare("RCA", "female", "pcb", 2, lambda n, at, ax, up: cbin.rca_pcb_jack(n, at, ax, up), **_RCA)

_BAN = dict(current_a=15.0, voltage_v=1000.0, impedance_ohm=None, cycles=10000)
declare("banana-4mm", "male", "cable", 1, lambda n, at, ax, up: cbin.banana_plug(n, at, ax), **_BAN)
declare("banana-4mm", "female", "inline", 1, lambda n, at, ax, up: cbin.banana_cable_jack(n, at, ax), **_BAN)
declare("banana-4mm", "female", "panel", 1, lambda n, at, ax, up: cbin.banana_jack(n, at, ax), **_BAN)

for _pos, _con in ((8, 8), (6, 4)):
    _v = f"{_pos}P{_con}C"
    _r = dict(current_a=1.5, voltage_v=125.0, impedance_ohm=100.0 if _pos == 8 else None, cycles=750)
    declare(f"modular-{_pos}P", "male", "cable", _con,
            lambda n, at, ax, up, p=_pos, c=_con: cbin.modular_plug(n, at, ax, up, positions=p, contacts=c),
            variant=_v, **_r)
    declare(f"modular-{_pos}P", "female", "inline", _con,
            lambda n, at, ax, up, p=_pos: cbin.modular_coupler(n, at, ax, up, positions=p), variant=_v, **_r)
    declare(f"modular-{_pos}P", "female", "panel", _con,
            lambda n, at, ax, up, p=_pos: cbin.modular_jack(n, at, ax, up, positions=p), variant=_v, **_r)
    declare(f"modular-{_pos}P", "female", "pcb", _con,
            lambda n, at, ax, up, p=_pos: cbin.modular_pcb_jack(n, at, ax, up, positions=p), variant=_v, **_r)

# Molex-style wire-to-board and wire-to-wire housings: a pinout is a variant
_MOLEX_R = {"KK-254": 4.0, "Micro-Fit-3.0": 5.0, "Mini-Fit-Jr": 9.0, "8981": 11.0}
for _fam, (_rows, _cols) in (("Mini-Fit-Jr", (2, 2)), ("Mini-Fit-Jr", (2, 4)), ("Micro-Fit-3.0", (2, 2)),
                             ("KK-254", (1, 3)), ("8981", (1, 4))):
    _v = f"{_rows}x{_cols}"
    _r = dict(current_a=_MOLEX_R[_fam], voltage_v=600.0 if _fam != "KK-254" else 250.0, impedance_ohm=None, cycles=30)
    for _g, _m in (("female", "inline"), ("male", "cable"), ("male", "pcb")):
        declare(f"molex-{_fam}", _g, _m, _rows * _cols,
                lambda n, at, ax, up, f=_fam, r=_rows, c=_cols, g=_g, m=_m: cbin.molex(
                    n, at, ax, up, family=f, rows=r, cols=c, gender=g, side="board" if m == "pcb" else "cable"),
                variant=_v, **_r)

# D-subminiature: every shell, both densities, both genders, every mount
for _density in ("standard", "high"):
    for _shell in cbin.DSUB_SHELLS:
        _v = cbin.dsub_name(_shell, _density)
        _n = sum(cbin.DSUB_ROWS[_density][_shell])
        _r = dict(current_a=5.0 if _density == "standard" else 3.0, voltage_v=250.0, impedance_ohm=None, cycles=500)
        for _g, _m, _dm in (("male", "cable", "cable"), ("female", "inline", "cable"),
                            ("male", "panel", "panel"), ("female", "panel", "panel"),
                            ("male", "pcb", "pcb"), ("female", "pcb", "pcb")):
            declare("D-sub", _g, _m, _n,
                    lambda n, at, ax, up, s=_shell, d=_density, g=_g, dm=_dm: cbin.dsub(
                        n, at, ax, up, shell=s, density=d, gender=g, mount=dm),
                    variant=_v, **_r)

# optical
_TOS = dict(bandwidth_hz=None, data_rate_bps=125e6, wavelength_m=650e-9, voltage_v=None, current_a=None, cycles=1000)
declare("TOSLINK", "male", "cable", 1, lambda n, at, ax, up: cbin.toslink_plug(n, at, ax, up), medium="optical", **_TOS)
declare("TOSLINK", "female", "panel", 1, lambda n, at, ax, up: cbin.toslink_jack(n, at, ax, up), medium="optical",
        **_TOS)
declare("TOSLINK", "female", "pcb", 1, lambda n, at, ax, up: cbin.toslink_jack(n, at, ax, up), medium="optical",
        **_TOS)
for _fam, _plug, _fib in (("LC", cbin.lc_plug, "om3"), ("SC", cbin.sc_plug, "singlemode")):
    _r = dict(wavelength_m=850e-9 if _fib == "om3" else 1310e-9, insertion_loss_db=0.3, cycles=500)
    declare(_fam, "male", "cable", 1, lambda n, at, ax, up, f=_plug, b=_fib: f(n, at, ax, up, fibre=b),
            medium="optical", variant=_fib, **_r)
# The IBM Data Connector (Token Ring, IBM Cabling System Type 1): hermaphroditic, two shielded pairs.
def _ibm_simple(mount):
    """The IBM Data Connector at a distance: its body, nose and tongue, one
    gold strip for the four contacts, and its relief or flange, coarse."""
    def build(identity, at, axis, up):
        full = cbin.ibm_data_connector(identity, at, axis, up, mount=mount)
        keep = {"", "nose", "tongue", "relief", "flange"}
        out = [q for q in full if q.identity[len(identity) + 1:] in keep or q.identity == identity]
        c = [q for q in full if q.identity.startswith(identity + ".contact_")]
        lo, hi = c[0], c[-1]
        import numpy as np
        mid = 0.5 * (np.asarray(lo.position) + np.asarray(hi.position))
        span = 0.5 * float(np.linalg.norm(np.asarray(hi.position) - np.asarray(lo.position)))
        h = lo.half_extent_m
        out.append(cbin._box(f"{identity}.contacts", mid, (span + h[0], h[1], h[2]), lo.attributes["box_axes"],
                             "gold-plate"))
        return simplify(out)
    return build


_IBM = dict(impedance_ohm=150.0, voltage_v=None, current_a=None, bandwidth_hz=16e6, cycles=500)
declare("IBM-DC", "hermaphroditic", "cable", 4, lambda n, at, ax, up: cbin.ibm_data_connector(n, at, ax, up),
        simple=_ibm_simple("cable"), **_IBM)
declare("IBM-DC", "hermaphroditic", "panel", 4,
        lambda n, at, ax, up: cbin.ibm_data_connector(n, at, ax, up, mount="panel"), simple=_ibm_simple("panel"),
        **_IBM)
declare("LC", "female", "panel", 2, lambda n, at, ax, up: cbin.lc_adapter(n, at, ax, up), medium="optical",
        variant="om3", wavelength_m=850e-9, insertion_loss_db=0.3, cycles=500)
declare("ST", "male", "cable", 1, lambda n, at, ax, up: cbin.st_plug(n, at, ax), medium="optical",
        variant="multimode", wavelength_m=850e-9, insertion_loss_db=0.5, cycles=500)


# ---------------------------------------------------------------------
#  THE SECOND TRAY: inline sockets, board jacks, optical, D-subs
# ---------------------------------------------------------------------
# mains: the IEC 60320 cord ends a rack's cords carry, the NEMA plugs and
# receptacles of a North American wall, and machine sim's heavier power
# (hardware_catalogue's NEMA 5-20, IEC 60309 and MIL Class L, whose
# construction records `catalogue` names: those records' contacts, seals and
# ratings are the reference; these are their drawings)
_IEC = dict(voltage_v=250.0, current_a=15.0, impedance_ohm=None, cycles=5000)
declare("IEC-C13/C14", "female", "cable", 3, lambda n, at, ax, up: cbin.iec_c13(n, at, ax, up),
        variant="C13 connector", **_IEC)
declare("IEC-C13/C14", "male", "cable", 3, lambda n, at, ax, up: cbin.iec_c14_plug(n, at, ax, up),
        variant="C14 plug", **_IEC)
declare("NEMA-5-15", "male", "cable", 3, lambda n, at, ax, up: cbin.nema_plug(n, at, ax, up, amps=15),
        voltage_v=125.0, current_a=15.0, cycles=5000)
declare("NEMA-5-15", "female", "panel", 3, lambda n, at, ax, up: cbin.nema_receptacle(n, at, ax, up, amps=15),
        voltage_v=125.0, current_a=15.0, cycles=5000)
declare("NEMA-5-20", "male", "cable", 3, lambda n, at, ax, up: cbin.nema_plug(n, at, ax, up, amps=20),
        voltage_v=125.0, current_a=20.0, cycles=5000, catalogue="home.nema5-20.plug")
declare("NEMA-5-20", "female", "panel", 3, lambda n, at, ax, up: cbin.nema_receptacle(n, at, ax, up, amps=20),
        voltage_v=125.0, current_a=20.0, cycles=5000, catalogue="home.nema5-20.receptacle")
declare("IEC-60309", "male", "cable", 4, lambda n, at, ax, up: cbin.iec60309_plug(n, at, ax, up),
        variant="3P+E 7h 480 V", voltage_v=480.0, current_a=60.0, catalogue="industrial.iec60-480-7h.plug")
declare("IEC-60309", "female", "panel", 4, lambda n, at, ax, up: cbin.iec60309_receptacle(n, at, ax, up),
        variant="3P+E 7h 480 V", voltage_v=480.0, current_a=60.0, catalogue="industrial.iec60-480-7h.receptacle")
declare("Class-L", "male", "cable", 5, lambda n, at, ax, up: cbin.class_l_plug(n, at, ax, up),
        variant="shell 32-12", voltage_v=208.0, current_a=60.0, catalogue="military.class-l32-12.plug")
declare("Class-L", "female", "panel", 5, lambda n, at, ax, up: cbin.class_l_receptacle(n, at, ax, up),
        variant="shell 32-12", voltage_v=208.0, current_a=60.0, catalogue="military.class-l32-12.receptacle")


def _x_span(p):
    """A part's reach along x: (low, high)."""
    import numpy as np
    pos = np.asarray(p.position, float)
    at = p.attributes
    if at.get("sweep_points_m"):
        xs = [pos[0] + q[0] for q in at["sweep_points_m"]]
        r = at.get("sweep_radius_m", 0.0)
        return min(xs) - r, max(xs) + r
    if at.get("shape") == "lathe":
        ax = np.asarray(at["lathe_axis"], float)
        rmax = max(q[1] for q in at["lathe_profile_m"])
        xs = [pos[0] + ax[0] * q[0] for q in at["lathe_profile_m"]]
        pad = rmax * (1.0 - abs(ax[0]))
        return min(xs) - pad, max(xs) + pad
    if at.get("box_axes"):
        h = sum(abs(row[0]) * e for row, e in zip(at["box_axes"], p.half_extent_m))
        return pos[0] - h, pos[0] + h
    return pos[0] - p.half_extent_m[0], pos[0] + p.half_extent_m[0]


def parts_bin_2():
    """A second tray, laid out from the registry: inline (cable) sockets,
    optical plugs, D-subs on cables; and on the plate at the back, board
    jacks and panel D-subs and optical ports as they look through a
    faceplate."""
    from light_table_parts import _machine
    from machines import MachinePart
    m = _machine("connector-bin-2", "Connector bin 2", "Inline sockets, board jacks, optical and D-sub.")
    parts = [MachinePart("connector-bin-2.tray", "structural-member", (0.0, -0.002, 0.0), (0.19, 0.002, 0.12),
                         mass_kg=0.4, material="black_matte_paint", part_role="tray")]
    axis, up, y = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.009
    rows = [
        (0.05, [find("BNC", "female", "inline"), find("phone-1/4", "female", "inline", "TRS"),
                find("phone-3.5mm", "female", "inline", "TRS"), find("RCA", "female", "inline"),
                find("banana-4mm", "female", "inline"), find("modular-8P", "female", "inline"),
                find("molex-Mini-Fit-Jr", "male", "cable", "2x2")]),
        (0.065, [find("TOSLINK", "male", "cable"), find("LC", "male", "cable", "om3"), find("SC", "male", "cable"),
                 find("ST", "male", "cable")]),
        (0.105, [find("D-sub", "male", "cable", "DE-9"), find("D-sub", "female", "inline", "DE-9"),
                 find("D-sub", "male", "cable", "DB-25")]),
    ]
    import numpy as np
    for r, (_pitch, row) in enumerate(rows):
        x = -0.17
        for c, spec in enumerate(row):
            name = f"connector-bin-2.item_{r + 1}_{c + 1}"
            probe = spec.parts(name, (0.0, 0.0, 0.0), axis, up)   # laid end to end by their own lengths
            lo = min(_x_span(p)[0] for p in probe)
            hi = max(_x_span(p)[1] for p in probe)
            parts += spec.parts(name, (x - lo, y, 0.085 - r * 0.045), axis, up)
            x += (hi - lo) + 0.012
    # duplex LC on its own, beside the optical row
    parts += cbin.lc_plug("connector-bin-2.item_2_5", (0.06, y, 0.040), axis, up, fibre="multimode", duplex=True)
    plate_z = -0.105
    parts.append(MachinePart("connector-bin-2.plate", "structural-member", (0.0, 0.045, plate_z - 0.00075),
                             (0.18, 0.045, 0.00075), mass_kg=0.2, material="aluminium", part_role="panel"))
    face = (0.0, 0.0, 1.0)                                  # the plate's outward normal, toward the viewer
    panel = [(find("D-sub", "female", "panel", "DE-15 HD"), 0.045), (find("D-sub", "male", "panel", "DE-9"), 0.045),
             (find("D-sub", "female", "pcb", "DB-25"), 0.07), (find("TOSLINK", "female", "panel"), 0.03),
             (find("LC", "female", "panel"), 0.03), (find("BNC", "female", "pcb"), 0.03),
             (find("phone-3.5mm", "female", "pcb", "TRS"), 0.025), (find("RCA", "female", "pcb"), 0.03),
             (find("modular-8P", "female", "pcb"), 0.035)]
    x = -0.165
    for k, (spec, w) in enumerate(panel):
        row_y = 0.065 if k < 4 else 0.025
        if k == 4:
            x = -0.165
        parts += spec.parts(f"connector-bin-2.panel_{k + 1}", (x + 0.5 * w, row_y, plate_z), face, up)
        x += w + 0.012
    m.parts = parts
    return m


CONNECTOR_PARTS = {"connector-bin-2": parts_bin_2}

declare("SC", "female", "panel", 1, lambda n, at, ax, up: cbin.sc_adapter(n, at, ax, up), medium="optical",
        variant="singlemode", wavelength_m=1310e-9, insertion_loss_db=0.3, cycles=500)
declare("ST", "female", "panel", 1, lambda n, at, ax, up: cbin.st_adapter(n, at, ax), medium="optical",
        variant="multimode", wavelength_m=850e-9, insertion_loss_db=0.5, cycles=500)


# ---------------------------------------------------------------------
#  THE CATALOGUE: every declared connector on one tray
# ---------------------------------------------------------------------
CATALOGUE_WIDTH = 0.62


def catalogue(detail="full"):
    """Every connector in the registry, a family to a row: the cable and
    inline parts lying along the row, the panel and board parts standing in
    a strip of aluminium plate at the row's end, mouths up, their backs
    hanging under it as they would behind a faceplate."""
    import numpy as np
    from light_table_parts import _machine
    from machines import MachinePart
    key = "connector-catalogue" + ("" if detail == "full" else "-simple")
    m = _machine(key, "Connector catalogue" + ("" if detail == "full" else " (simple)"),
                 "Every connector the registry declares, " + detail + ".")
    lying, standing = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    rows, order = {}, []
    for spec in REGISTRY:
        fam = spec.family if spec.family != "D-sub" else f"D-sub {spec.variant}"
        if fam not in rows:
            rows[fam] = []
            order.append(fam)
        rows[fam].append(spec)
    parts, z, gap = [], 0.0, 0.010
    for r, fam in enumerate(order):
        x, depth = -0.5 * CATALOGUE_WIDTH, 0.0
        for c, spec in enumerate(rows[fam]):
            name = f"{key}.r{r + 1}_{c + 1}"
            panel = spec.mount in ("panel", "pcb")
            axis, up = (standing, (0.0, 0.0, -1.0)) if panel else (lying, standing)
            probe = spec.parts(name, (0.0, 0.0, 0.0), axis, up, detail=detail)
            lo = min(_x_span(p)[0] for p in probe)
            hi = max(_x_span(p)[1] for p in probe)
            zs = [_z_span(p) for p in probe]
            zlo, zhi = min(q[0] for q in zs), max(q[1] for q in zs)
            if x + (hi - lo) > 0.5 * CATALOGUE_WIDTH and x > -0.5 * CATALOGUE_WIDTH:
                x, z = -0.5 * CATALOGUE_WIDTH, z - depth - gap
                depth = 0.0
            y = 0.035 if panel else 0.010
            at = (x - lo, y, z - zhi)
            parts += spec.parts(name, at, axis, up, detail=detail)
            if panel:                                         # its patch of faceplate
                parts.append(MachinePart(f"{name}_plate", "structural-member",
                                         (x + 0.5 * (hi - lo), y - 0.00075, z - 0.5 * (zhi - zlo)),
                                         (0.5 * (hi - lo) + 0.003, 0.00075, 0.5 * (zhi - zlo) + 0.003),
                                         mass_kg=0.01, material="aluminium", part_role="panel"))
            x += (hi - lo) + gap
            depth = max(depth, zhi - zlo)
        z -= depth + 2.0 * gap
    span = -z
    parts.insert(0, MachinePart(f"{key}.tray", "structural-member", (0.0, -0.002, -0.5 * span + 0.01),
                                (0.5 * CATALOGUE_WIDTH + 0.02, 0.002, 0.5 * span + 0.02), mass_kg=1.0,
                                material="black_matte_paint", part_role="tray"))
    m.parts = parts
    return m


def _z_span(p):
    """A part's reach along z: (low, high)."""
    import numpy as np
    pos = np.asarray(p.position, float)
    at = p.attributes
    if at.get("sweep_points_m"):
        zs = [pos[2] + q[2] for q in at["sweep_points_m"]]
        r = at.get("sweep_radius_m", 0.0)
        return min(zs) - r, max(zs) + r
    if at.get("shape") == "lathe":
        ax = np.asarray(at["lathe_axis"], float)
        rmax = max(q[1] for q in at["lathe_profile_m"])
        zs = [pos[2] + ax[2] * q[0] for q in at["lathe_profile_m"]]
        pad = rmax * (1.0 - abs(ax[2]))
        return min(zs) - pad, max(zs) + pad
    if at.get("box_axes"):
        h = sum(abs(row[2]) * e for row, e in zip(at["box_axes"], p.half_extent_m))
        return pos[2] - h, pos[2] + h
    return pos[2] - p.half_extent_m[2], pos[2] + p.half_extent_m[2]


CONNECTOR_PARTS["connector-catalogue"] = lambda: catalogue("full")
CONNECTOR_PARTS["connector-catalogue-simple"] = lambda: catalogue("simple")
