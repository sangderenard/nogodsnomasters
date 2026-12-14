"""Integrated-circuit packages and the things that hold them: the parts a
chip programmer works with.

  dip            a dual-in-line package: plastic (black epoxy, its pin-1
                 notch) or ceramic (a CerDIP: white body, gold lid, as a
                 big processor came), 0.3 or 0.6 in between its rows. Its
                 print is its marking; a blank has none.
  dip_module     a small board on DIP pins: a whole circuit that drops into
                 a DIP socket as one chip (a BASIC Stamp is one). How a
                 nested board goes in a socket.
  zif            a universal zero-insertion-force socket: one long socket
                 whose contacts take any DIP up to its length, 0.3 or 0.6 in
                 wide, pin 1 at the lever's end; the lever down locks it.
  breadboard     a solderless breadboard: five-hole tie strips either side
                 of a centre channel a 0.3 in DIP straddles, power rails
                 down its edges; any DIP goes in with no matching socket.

Every part lies on a surface with normal `n`, its length along `u` (pin 1
toward -u). Dimensions are the standard 0.1 in (2.54 mm) pitch's.
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin
import print_labels

PITCH = 0.00254
ROW_DIP_PINS = 20
#: a DIP's body: width for each row spacing (m), its thickness (plastic, ceramic)
DIP_BODY_W = {0.3: 0.00635, 0.6: 0.0140, 0.9: 0.0216}
DIP_THICK = {"plastic": 0.0033, "ceramic": 0.0042}
#: a universal ZIF: its body's half width and height (m), the lever's reach
ZIF_HALF_W, ZIF_H, ZIF_LEVER = 0.0125, 0.0105, 0.018


def _frame(u, n):
    u = np.asarray(u, float) / np.linalg.norm(u)
    n = np.asarray(n, float) / np.linalg.norm(n)
    return u, np.cross(n, u), n                    # u along, w across, n up


def dip_length(pins):
    return (pins // 2) * PITCH + 0.0013


def dip(identity, centre, u=(1.0, 0.0, 0.0), n=(0.0, 0.0, 1.0), *, pins=16, rows=0.3, kind="plastic",
        marking="", blank=False, contract=None):
    """A DIP lying with its pins' seating plane at `centre` (its body above it along n). `marking`: the
    lines printed on its top (\\n between lines); a blank carries none. `contract`: the chip's contract
    (chip_programmer.ChipContract.record()), on its body part."""
    u, w, n = _frame(u, n)
    c = np.asarray(centre, float)
    length, width, thick = dip_length(pins), DIP_BODY_W[rows], DIP_THICK[kind]
    body_c = c + n * (0.0008 + 0.5 * thick)
    attrs = {"ic": {"package": f"{'CerDIP' if kind == 'ceramic' else 'PDIP'}-{pins}", "pins": pins,
                    "rows_in": rows, "blank": bool(blank)}}
    if contract is not None:
        attrs["chip_contract"] = contract
    parts = [cbin._box(identity, body_c, (0.5 * length, 0.5 * width, 0.5 * thick), [u, w, n],
                       "white-enamel" if kind == "ceramic" else "black_matte_paint", role="ic-package", **attrs)]
    top = body_c + n * 0.5 * thick
    if kind == "ceramic":                          # the gold lid over the die cavity
        parts.append(cbin._box(f"{identity}.lid", top + n * 0.0002,
                               (0.30 * length, 0.32 * width, 0.0002), [u, w, n], "gold-plate"))
    # pin 1's notch at the -u end
    parts.append(cbin._box(f"{identity}.notch", top - u * (0.5 * length - 0.0012) + n * 0.00005,
                           (0.0008, 0.0012, 0.00005), [u, w, n], "black-nylon"))
    # the pins: a shoulder out of each side, down to the seating plane
    half_row = 0.5 * rows * 0.0254
    for k in range(pins // 2):
        x = (k - 0.5 * (pins // 2 - 1)) * PITCH
        for side in (-1.0, 1.0):
            p = c + u * x + w * side * half_row + n * 0.0012
            parts.append(cbin._box(f"{identity}.pin_{k if side < 0 else pins - 1 - k}", p,
                                   (0.00025, 0.0003, 0.0012), [u, w, n], "tinned-copper"))
            shoulder = c + u * x + w * side * 0.5 * (half_row + 0.5 * width) + n * (0.0008 + 0.4 * thick)
            parts.append(cbin._box(f"{identity}.leg_{k if side < 0 else pins - 1 - k}", shoulder,
                                   (0.0004, 0.5 * (half_row - 0.5 * width) + 0.0002, 0.00012), [u, w, n],
                                   "tinned-copper"))
    if marking and not blank:
        lines = marking.split("\n")
        h = min(0.0011, 0.8 * width / (len(lines) * 1.6))
        for j, text in enumerate(lines):
            off = (0.5 * (len(lines) - 1) - j) * 1.5 * h
            along = 0.40 * length if kind == "ceramic" else 0.0010     # a CerDIP's print beside its lid
            parts.append(print_labels.decal(f"{identity}.mark_{j}", text,
                                            top + w * off + u * along + n * 0.0001, u, n, h,
                                            ink="pad-white" if kind == "plastic" else "pad-black"))
    return parts


def dip_module(identity, centre, u=(1.0, 0.0, 0.0), n=(0.0, 0.0, 1.0), *, pins=24, marking="",
               contract=None, chips=2):
    """A small board on 0.6 in DIP pins: the card, its pins under it, a few parts on it (a chip or two, a
    crystal, a regulator, caps). A nested circuit as one insert."""
    u, w, n = _frame(u, n)
    c = np.asarray(centre, float)
    length, width = dip_length(pins) + 0.002, 0.0175
    card_c = c + n * 0.0040
    attrs = {"ic": {"package": f"DIP-{pins} module", "pins": pins, "rows_in": 0.6, "blank": False}}
    if contract is not None:
        attrs["chip_contract"] = contract
    parts = [cbin._box(identity, card_c, (0.5 * length, 0.5 * width, 0.0008), [u, w, n], "fr4-laminate",
                       role="ic-package", **attrs)]
    half_row = 0.5 * 0.6 * 0.0254
    for k in range(pins // 2):
        x = (k - 0.5 * (pins // 2 - 1)) * PITCH
        for side in (-1.0, 1.0):
            parts.append(cbin._box(f"{identity}.pin_{k if side < 0 else pins - 1 - k}",
                                   c + u * x + w * side * half_row + n * 0.0016, (0.00025, 0.00025, 0.0016),
                                   [u, w, n], "gold-plate"))
    top = card_c + n * 0.0008
    for k in range(chips):                         # the module's own chips (SOIC-sized bodies)
        x = (k - 0.5 * (chips - 1)) * 0.011 - 0.004
        parts.append(cbin._box(f"{identity}.chip_{k}", top + u * x + n * 0.0008, (0.0045, 0.0028, 0.0008),
                               [u, w, n], "black_matte_paint", role="component"))
    parts.append(cbin._box(f"{identity}.crystal", top + u * (0.5 * length - 0.006) + n * 0.0012,
                           (0.0025, 0.0011, 0.0012), [u, w, n], "nickel-plate", role="component"))
    parts.append(cbin._box(f"{identity}.regulator", top - u * (0.5 * length - 0.005) + n * 0.0009,
                           (0.0016, 0.0032, 0.0009), [u, w, n], "black_matte_paint", role="component"))
    for k in range(3):
        parts.append(cbin._box(f"{identity}.cap_{k}", top + u * (0.010 - k * 0.003) + w * 0.0058 + n * 0.0004,
                               (0.0008, 0.0005, 0.0004), [u, w, n], "fibre-beige", role="component"))
    if marking:
        parts.append(print_labels.decal(f"{identity}.mark", marking, top - w * 0.0060 + n * 0.0001, u, n, 0.0010,
                                        ink="silkscreen"))
    return parts


def zif(identity, centre, u=(1.0, 0.0, 0.0), n=(0.0, 0.0, 1.0), *, pins=48, locked=True, label=None):
    """A universal ZIF socket standing on a surface at `centre`: its body, its contact slots, the lever
    along its side (down when `locked`). Returns (parts, seat): seat is where a DIP's pin 1 end sits (the
    seating plane's centre for a chip of the socket's own length; a shorter chip sits from pin 1, at the
    lever end)."""
    u, w, n = _frame(u, n)
    c = np.asarray(centre, float)
    length = dip_length(pins) + 0.008
    body_c = c + n * 0.5 * ZIF_H
    parts = [cbin._box(identity, body_c, (0.5 * length, ZIF_HALF_W, 0.5 * ZIF_H), [u, w, n], "fr4-laminate",
                       role="ic-socket", socket={"kind": "universal-zif", "pins": pins, "rows_in": (0.3, 0.6),
                                                 "locked": bool(locked)})]
    top = body_c + n * 0.5 * ZIF_H
    for side in (-1.0, 1.0):                      # the two long rows of contact slots, wide enough for 0.3 or 0.6
        parts.append(cbin._box(f"{identity}.slots_{'a' if side < 0 else 'b'}",
                               top + w * side * 0.5 * (0.3 + 0.6) * 0.5 * 0.0254 + n * 0.00005,
                               (0.5 * (pins // 2) * PITCH, 0.5 * (0.15 * 0.0254 + 0.0010), 0.00005), [u, w, n],
                               "black_matte_paint"))
    # the lever: its pivot at the -u end, its arm along the side, its knob
    pivot = c - u * (0.5 * length - 0.002) + w * (ZIF_HALF_W + 0.0012) + n * (0.6 * ZIF_H)
    a = u * np.cos(np.radians(0 if locked else 80)) + n * np.sin(np.radians(0 if locked else 80))
    arm_end = pivot + a * (length - 0.004)
    parts.append(cbin._tube(f"{identity}.lever", [pivot, arm_end], 0.0009, "steel-plate", role="ic-socket-lever",
                            sides=8))
    parts.append(cbin._box(f"{identity}.lever_knob", arm_end + a * 0.003, (0.004, 0.0028, 0.0028),
                           [a, w, np.cross(a, w)], "black-nylon"))
    if label:
        parts.append(print_labels.decal(f"{identity}.label", label, c + w * -(ZIF_HALF_W + 0.0040), u, n,
                                        0.0028, ink="pad-white"))
    seat = c - u * (0.5 * length - 0.004) + n * ZIF_H
    return parts, (seat, u, n)


def seat_at(seat, pins):
    """Where a DIP of `pins` pins centres in a ZIF whose seat is `seat` (pin 1 at the lever end)."""
    p, u, _n = seat
    return p + u * 0.5 * dip_length(pins)


def breadboard(identity, centre, u=(1.0, 0.0, 0.0), n=(0.0, 0.0, 1.0), *, columns=30):
    """A solderless breadboard (columns x 2 five-hole strips, rails both edges): its white body, its tie
    strips' holes as dark slots, the red and blue rail lines. Returns (parts, straddle): straddle(column)
    the seating point of a 0.3 in DIP whose pin 1 is at `column`, across the channel."""
    u, w, n = _frame(u, n)
    c = np.asarray(centre, float)
    length = columns * PITCH + 0.008
    width = 0.0545
    body_c = c + n * 0.0042
    parts = [cbin._box(identity, body_c, (0.5 * length, 0.5 * width, 0.0042), [u, w, n], "white-enamel",
                       role="breadboard", breadboard={"columns": columns, "tie_points": columns * 10 + 4 * 25})]
    top = body_c + n * 0.0042
    x0 = -0.5 * (columns - 1) * PITCH
    for k in range(columns):                       # each column's two five-hole strips as one dark slot each
        for side in (-1.0, 1.0):
            parts.append(cbin._box(f"{identity}.strip_{k}_{'a' if side < 0 else 'b'}",
                                   top + u * (x0 + k * PITCH) + w * side * (0.0038 + 2 * PITCH) + n * 0.00005,
                                   (0.00045, 2 * PITCH + 0.00045, 0.00005), [u, w, n], "black_matte_paint"))
    parts.append(cbin._box(f"{identity}.channel", top + n * 0.00005, (0.5 * length - 0.002, 0.0011, 0.00005),
                           [u, w, n], "fibre-beige"))
    for side in (-1.0, 1.0):                       # the power rails: holes and their red / blue lines
        for j, (off, mat) in enumerate(((0.0220, "cable-band-red"), (0.0245, "cable-band-blue"))):
            rail = top + w * side * off + n * 0.00005
            parts.append(cbin._box(f"{identity}.rail_{'a' if side < 0 else 'b'}{j}", rail,
                                   (0.5 * length - 0.004, 0.00045, 0.00005), [u, w, n], "black_matte_paint"))
            parts.append(cbin._box(f"{identity}.rail_line_{'a' if side < 0 else 'b'}{j}",
                                   rail + w * side * 0.0011, (0.5 * length - 0.004, 0.00015, 0.00005), [u, w, n],
                                   mat))

    def straddle(column, pins):
        return top + u * (x0 + (column + 0.5 * (pins // 2 - 1)) * PITCH)

    return parts, straddle
