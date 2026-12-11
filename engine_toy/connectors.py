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
    gender: str                      # "male" (pins, plug) or "female" (sockets, jack)
    mount: str                       # one of MOUNTS
    contacts: int                    # conductors carried (a coax's centre and shield: 2)
    medium: str = "electrical"       # or "optical"
    ratings: dict = field(default_factory=dict)
    build: Callable | None = None    # build(identity, at, axis, up) -> [MachinePart]
    variant: str = ""                # what tells it from its siblings (poles, shell, fibre)

    @property
    def key(self):
        return (self.family, self.gender, self.mount, self.variant)

    def parts(self, identity, at, axis, up=(0.0, 1.0, 0.0)):
        if self.build is None:
            raise ValueError(f"{self.family} {self.gender} on a {self.mount} has no drawing yet")
        return self.build(identity, at, axis, up)


REGISTRY: list[ConnectorSpec] = []


def declare(family, gender, mount, contacts, build, *, medium="electrical", variant="", **ratings):
    if mount not in MOUNTS:
        raise ValueError(f"mount {mount!r} is not one of {MOUNTS}")
    spec = ConnectorSpec(family, gender, mount, contacts, medium, dict(ratings), build, variant)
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
    if a.family != b.family or a.gender == b.gender:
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
def _bnc_panel(identity, at, axis, up):
    """The bench's own panel BNC (lab_instrument), `axis` its face normal."""
    import numpy as np
    n = np.asarray(axis, float)
    out = lab.bnc_jack(identity, "in", *map(float, at), tuple(n.tolist()), label="IN", carries="signal",
                       flow="in")
    parts = out[0] if isinstance(out, tuple) else out
    return list(parts) if isinstance(parts, (list, tuple)) else [parts]


def _bnc_plug(identity, at, axis, up):
    import cable_bake as cb
    return cb.bnc_plug_parts(identity, at, axis, cb.CABLES["RG-58"]["radius"], connected_to=None)


_BNC = dict(impedance_ohm=50.0, voltage_v=500.0, current_a=None, bandwidth_hz=4e9, cycles=500)
declare("BNC", "male", "cable", 2, _bnc_plug, **_BNC)
declare("BNC", "female", "inline", 2, lambda n, at, ax, up: cbin.bnc_cable_jack(n, at, ax), **_BNC)
declare("BNC", "female", "panel", 2, _bnc_panel, **_BNC)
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
declare("LC", "female", "panel", 2, lambda n, at, ax, up: cbin.lc_adapter(n, at, ax, up), medium="optical",
        variant="om3", wavelength_m=850e-9, insertion_loss_db=0.3, cycles=500)
declare("ST", "male", "cable", 1, lambda n, at, ax, up: cbin.st_plug(n, at, ax), medium="optical",
        variant="multimode", wavelength_m=850e-9, insertion_loss_db=0.5, cycles=500)


# ---------------------------------------------------------------------
#  THE SECOND TRAY: inline sockets, board jacks, optical, D-subs
# ---------------------------------------------------------------------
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
