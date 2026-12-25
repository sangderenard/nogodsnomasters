"""The ink a legend is printed in follows the surface it lies on.

A legend is drawn on a face before the house decides what the face is made of: the same panel is a black solder mask on
one instrument and bare aluminium on another. White ink on bare aluminium cannot be read, neither at the rack nor on a
photograph of it, so a white or black print that does not stand out from its face takes the other of the two inks.

  contrast        the ratio of two colours' luminances, the way legibility is rated (1 none, 21 black on white)
  legible_inks    every white or black print of a scene graph, against the nearest face under it in the same machine
"""
from __future__ import annotations

import re
from collections import Counter

import numpy as np

#: the least a legend must stand out from its face (WCAG's figure for large text)
READABLE = 3.
#: the inks a panel shop chooses between; laser marks, pencil and yellow are what they are
INKS = ("print-silkscreen", "print-pad-white", "print-pad-black")
#: a circuit board's legend is white on its solder mask, whatever the mask's colour
BOARDS = ("fr4-laminate", "polyimide", "kapton")
#: how far from the print its face may lie: a recessed or dished panel's stock is thicker than the face it shows
REACH = .008
#: half the width of the least face a legend is printed on: a vent's hole or a lamp under it is not its face
LEAST = .003


def luminance(colour):
    return float(np.dot(colour, (.2126, .7152, .0722)))


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + .05)/(low + .05)


def colour_of(material):
    from studio_materials import _studio_catalog, entry

    return _studio_catalog()[entry(material)["studio"]]["albedo"]


def _box(node):
    axes = node.get("box_axes")
    if axes is None and node.get("loft_normal") is not None:       # a turned loft keeps its own frame
        u, n = np.asarray(node["loft_u"], float), np.asarray(node["loft_normal"], float)
        axes = np.stack((u, np.cross(n, u), n))
    axes = np.eye(3) if axes is None else np.asarray(axes, float).reshape(3, 3)
    return np.asarray(node["reference_position"], float), np.asarray(node["body_half_extent_m"], float), axes


def legible_inks(nodes):
    """Set the ink of every print of `nodes` that cannot be read on its face; the number changed."""
    scopes = {}
    for node in nodes:
        if node.get("body_half_extent_m") is not None and node.get("reference_position") is not None:
            scopes.setdefault(node["identity"].rpartition("/")[0], []).append(node)
    changed = 0
    for scope in scopes.values():
        prints = [n for n in scope if n.get("material") in INKS]
        faces = [n for n in scope if not str(n.get("material", "")).startswith("print-") and n.get("material")]
        if not prints or not faces:
            continue
        boxes = [_box(n) for n in faces]
        centres = np.array([b[0] for b in boxes])
        halves = np.array([b[1] for b in boxes])
        axes = np.array([b[2] for b in boxes])
        # one legend may be many dots of ink: they are printed in one pass
        legends = {}
        for node in prints:
            at, half, own = _box(node)
            normal = own[int(np.argmin(half))]
            local = np.einsum("nij,nj->ni", axes, at - centres)
            out = np.abs(np.einsum("nij,j->ni", axes, normal))
            facing = np.argmax(out, axis=1)
            rows = np.arange(len(faces))
            depth = np.abs(np.abs(local[rows, facing]) - halves[rows, facing])
            inside = np.abs(local) <= halves + 1e-6
            inside[rows, facing] = True
            wide = halves >= LEAST
            wide[rows, facing] = True
            under = wide.all(axis=1) & inside.all(axis=1) & (depth <= REACH) & (out[rows, facing] > .9)
            found = legends.setdefault(re.sub(r"_\d+$", "", node["identity"]), ([], Counter()))
            found[0].append(node)
            if under.any():
                # the thinnest stock the print lies in, else the nearest face it stands before
                within = np.abs(local[rows, facing]) <= halves[rows, facing] + 1e-6
                rank = np.where(within, halves[rows, facing] - 1., depth)
                found[1][faces[int(np.argmin(np.where(under, rank, np.inf)))]["material"]] += 1
        for dots, surfaces in legends.values():
            if not surfaces or (surface := surfaces.most_common(1)[0][0]) in BOARDS:
                continue
            face = colour_of(surface)
            best = max(("print-pad-white", "print-pad-black"), key=lambda ink: contrast(colour_of(ink), face))
            for node in dots:
                if node["material"] == best or contrast(colour_of(node["material"]), face) >= READABLE:
                    continue
                node["material"] = best
                if node.get("print"):
                    node["print"] = {**node["print"], "ink": best.removeprefix("print-")}
                changed += 1
    return changed
