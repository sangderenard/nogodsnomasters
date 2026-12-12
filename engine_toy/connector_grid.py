"""A panel's connectors organized into labelled grids.

Like connectors go together: a machine's sockets are grouped (by default by
what they are and which way they carry: the inputs, the outputs, a
reference pair; or into groups the machine names), each group laid out as
the rectangle of rows and columns that wastes fewest cells and fits, the
groups side by side across the free part of the panel. Each group is
framed by a thin white rule with its title in a space along its top, and
every socket has its own label space above it, as a well-made back panel
is screened.

    layout(groups, region)        the plan: each group's rectangle, its
                                  sockets' centres and label spaces
    rear_grid(host, identity, sockets, ...)
                                  the plan built on `host`'s back: its BNCs,
                                  the rules and the group titles, in the
                                  region its back panel leaves clear of its
                                  mains end (inlet, rocker, ground block)

A socket is (name, label, column, flow[, group]). Sizes: a BNC's nut is
11.1 mm across its flats (12.8 across its corners), so sockets sit 22 mm
apart across (a label's width) and 17.5 mm apart up (the nut in a 13.3 mm
zone, its label in a 4.2 mm band over it): one titled row fits a 1U back.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

#: a socket's cell: across, up (its nut and its label above it)
PITCH_X, PITCH_Y = 0.022, 0.0175
#: each kind of socket's cell (across, up): a BNC's 12.8 mm nut; an RCA's
#: 10 mm nut packs tighter; a speaker terminal is a red and black clip pair
#: side by side (lab_instrument.speaker_terminal)
KIND_PITCH = {"bnc": (PITCH_X, PITCH_Y), "rca": (0.0175, 0.0160), "speaker": (0.034, 0.0255)}
#: a crowded back's BNC cell across: the nut's 12.8 mm with 6 mm between nuts, a narrower label over it
DENSE_PITCH_X = 0.019
#: an RCA's pitch across a crowded back: 14 mm, as packed consumer backs (receivers, decks) space them
#: (a plug's barrel is under 10 mm across), and the gap between a crowded back's groups
DENSE_RCA_PITCH_X, DENSE_GROUP_GAP = 0.014, 0.005


def socket_kind(socket):
    """A socket's kind ("bnc", "rca", "speaker"): its sixth field's head
    ("rca:white" is an RCA in white), else a BNC."""
    return str(socket[5]).split(":", 1)[0] if len(socket) > 5 and socket[5] else "bnc"
#: a socket's label space above its centre: offset up, half extents
LABEL_UP, LABEL_HALF = 0.0087, (0.0095, 0.0018)
#: in a cell, the label's band along its top, the socket centred below it
LABEL_BAND = 0.0042
#: a group's frame: its rule's width, its padding inside, its title strip,
#: the gap between groups
RULE_W, FRAME_PAD, TITLE_H, GROUP_GAP = 0.0004, 0.0008, 0.0040, 0.006
#: the free region's margin inside the back panel's edge: across (the side
#: flanges' screws), at the top (the top flange's screws) and the bottom
EDGE_MARGIN, TOP_MARGIN, BOTTOM_MARGIN = 0.009, 0.0045, 0.0030
#: group order across the panel, and their titles
GROUP_ORDER = ("in", "out", "ref", "other")
GROUP_TITLES = {"in": "INPUTS", "out": "OUTPUTS", "ref": "REFERENCE", "other": "CONNECTIONS"}


@dataclass
class Group:
    key: str
    title: str
    sockets: list
    rows: int = 1
    cols: int = 1
    kind: str = "bnc"
    box: tuple = (0.0, 0.0, 0.0, 0.0)            # x0, x1, y0, y1 of its frame
    cells: list = field(default_factory=list)    # per socket: (x, y) of its centre


def group_key(socket):
    """A socket's group: its own fifth field, else "ref" for a reference
    signal, else its flow."""
    if len(socket) > 4 and socket[4]:
        return str(socket[4])
    column = str(socket[2])
    if column.startswith("ref") or "ref" in str(socket[1]).lower().split():
        return "ref"
    return socket[3] if socket[3] in ("in", "out") else "other"


def group_sockets(sockets):
    """Sockets into groups, in GROUP_ORDER (a named group after them, in
    first-seen order), each keeping its sockets' order."""
    groups = {}
    for s in sockets:
        groups.setdefault(group_key(s), []).append(s)
    order = [k for k in GROUP_ORDER if k in groups] + [k for k in groups if k not in GROUP_ORDER]
    out = []
    for k in order:
        kinds = {socket_kind(x) for x in groups[k]}
        if len(kinds) != 1:
            raise ValueError(f"group {k}: one kind of socket a group, not {sorted(kinds)}")
        out.append(Group(k, GROUP_TITLES.get(k, k.upper()), groups[k], kind=kinds.pop()))
    return out


def _frame_size(rows, cols, titled, kind="bnc"):
    px, py = KIND_PITCH[kind]
    return (cols * px + 2 * FRAME_PAD,
            rows * py + 2 * FRAME_PAD + (TITLE_H if titled else 0.0))


def _shapes(n, max_rows):
    """(rows, cols) for n sockets with at most max_rows rows: fewest empty
    cells first, then the narrowest."""
    shapes = [(r, math.ceil(n / r)) for r in range(1, min(n, max_rows) + 1)]
    return sorted(shapes, key=lambda rc: (rc[0] * rc[1] - n, rc[1]))


def layout(groups, region, *, titled=None):
    """Lay `groups` (group_sockets) out in `region` (x0, x1, y0, y1, the
    panel's own frame): each group's rows and columns (the shape wasting
    fewest cells that leaves the whole row of groups within the region's
    width), its frame box and its sockets' centres, row by row from the top
    left. The groups are centred across the region and stand at its top.
    `titled` None: titles when the height allows them (a 1U back may not).
    Raises if they cannot fit."""
    x0, x1, y0, y1 = region
    width, height = x1 - x0, y1 - y0
    if titled is None:
        titled = all(_frame_size(1, 1, True, g.kind)[1] <= height for g in groups)

    def max_rows(g):
        return int((height - 2 * FRAME_PAD - (TITLE_H if titled else 0.0)) // KIND_PITCH[g.kind][1])
    if any(max_rows(g) < 1 for g in groups):
        raise ValueError(f"a {height * 1000:.1f} mm high region holds no row of sockets")
    # start every group at its least wasteful shape; while too wide, take
    # another row on the widest group that can
    options = [_shapes(len(g.sockets), max_rows(g)) for g in groups]
    choice = [0] * len(groups)

    def total():
        return (sum(_frame_size(*options[i][choice[i]], titled, groups[i].kind)[0] for i in range(len(groups)))
                + GROUP_GAP * (len(groups) - 1))

    while total() > width:
        better = None
        for i, g in enumerate(groups):
            r, c = options[i][choice[i]]
            narrower = [j for j, (r2, c2) in enumerate(options[i]) if c2 < c]
            if narrower:
                j = min(narrower, key=lambda j: (options[i][j][0] * options[i][j][1] - len(g.sockets),
                                                  -options[i][j][1]))
                gain = c - options[i][j][1]
                if better is None or gain > better[0]:
                    better = (gain, i, j)
        if better is None:
            raise ValueError(f"{sum(len(g.sockets) for g in groups)} sockets do not fit "
                             f"a {width * 1000:.0f} x {height * 1000:.0f} mm region")
        choice[better[1]] = better[2]
    x = x0 + 0.5 * (width - total())
    for i, g in enumerate(groups):
        g.rows, g.cols = options[i][choice[i]]
        fw, fh = _frame_size(g.rows, g.cols, titled, g.kind)
        g.box = (x, x + fw, y1 - fh, y1)
        top = y1 - FRAME_PAD - (TITLE_H if titled else 0.0)
        px, py = KIND_PITCH[g.kind]
        g.cells = [(x + FRAME_PAD + (k % g.cols + 0.5) * px,
                    top - (k // g.cols) * py - LABEL_BAND - 0.5 * (py - LABEL_BAND))
                   for k in range(len(g.sockets))]
        x += fw + GROUP_GAP
    return groups, titled


#: what lies over a back panel's edge: the wrapper's flanges and their screws
EDGE_HULLS = ("wrapper-flange", "wrapper-screw")
#: a group frame's clearance under a flange or screw over it
OVER_CLEAR = 0.0015


def back_region(host, *, clear=0.014):
    """The free region of `host`'s back panel (x0, x1, y0, y1) and its face's
    z: inside its edge margin, left of its mains end (lab_instrument's inlet
    and ground block) by `clear`, and under (over) any flange or screw that
    lies across that span along its top (bottom) edge."""
    panel = next(p for p in host.parts if p.attributes.get("hull") == "back-panel")
    px, py, pz = panel.position
    hx, hy, hz = panel.half_extent_m
    x0, x1 = px - hx + EDGE_MARGIN, px + hx - EDGE_MARGIN
    ends = [p.position[0] - p.half_extent_m[0] for p in host.parts
            if p.part_role in ("power-inlet", "ground-terminal-block")]
    if ends:
        x1 = min(x1, min(ends) - clear)
    y0, y1 = py - hy + BOTTOM_MARGIN, py + hy - TOP_MARGIN
    import lab_instrument as lab
    reach = lab.SLIM_END_TAB + 0.01                    # what counts as at an end
    over = sorted((p for p in host.parts if p.attributes.get("hull") in EDGE_HULLS),
                  key=lambda p: abs(p.position[0] - px), reverse=True)
    for p in host.parts:                               # a fan or heatsink on the back
        if not p.attributes.get("back_keepout"):
            continue
        (x, _y, _z), (ex, _ey, _ez) = p.position, p.half_extent_m
        if x < px:
            x0 = max(x0, x + ex + clear)
        else:
            x1 = min(x1, x - ex - clear)
    for p in over:                                     # the ends first: they shorten the span
        (x, y, _z), (ex, ey, _ez) = p.position, p.half_extent_m
        if abs(y - py) < 0.5 * hy:                     # down a side: keep the span off it
            if x < px:
                x0 = max(x0, x + ex + OVER_CLEAR)
            else:
                x1 = min(x1, x - ex - OVER_CLEAR)
            continue
        if x + ex <= x0 or x - ex >= x1:
            continue                                   # beside the span
        if x + ex < px - hx + reach:
            x0 = max(x0, x + ex + OVER_CLEAR)          # a slim back's end tab, its screw
        elif x - ex > px + hx - reach:
            x1 = min(x1, x - ex - OVER_CLEAR)
        elif y > py:
            y1 = min(y1, y - ey - OVER_CLEAR)          # along the top edge
        else:
            y0 = max(y0, y + ey + OVER_CLEAR)          # along the bottom edge
    return (x0, x1, y0, y1), pz - hz


def _rule(identity, name, centre, half, face_z, label=None, region=None):
    from machines import MachinePart
    attrs = {}
    if label:
        attrs["control_label"] = label
        attrs["label_region"] = region
    return MachinePart(f"{identity}.{name}", "structural-member", (centre[0], centre[1], face_z - 0.0001),
                       (half[0], half[1], 0.0001), mass_kg=1e-5, material="white-enamel",
                       part_role="panel-screen", attributes=attrs)


def rear_grid(host, identity, sockets, *, region=None, titled=None, dense=False):
    """As _rear_grid; `dense` packs BNCs DENSE_PITCH_X and RCAs DENSE_RCA_PITCH_X across (a crowded back)."""
    if not dense:
        return _rear_grid(host, identity, sockets, region=region, titled=titled)
    wide = dict(KIND_PITCH)
    KIND_PITCH["bnc"] = (DENSE_PITCH_X, wide["bnc"][1])
    KIND_PITCH["rca"] = (DENSE_RCA_PITCH_X, wide["rca"][1])
    global GROUP_GAP
    gap, GROUP_GAP = GROUP_GAP, DENSE_GROUP_GAP
    try:
        return _rear_grid(host, identity, sockets, region=region, titled=titled)
    finally:
        KIND_PITCH.update(wide)
        GROUP_GAP = gap


def _rear_grid(host, identity, sockets, *, region=None, titled=None):
    """`sockets` (name, label, column, flow[, group[, kind]]) on `host`'s back
    (BNCs, or as each socket's kind says: "rca:<colour>", "speaker")
    in labelled groups (see the module's note); `region` overrides the free
    region back_region finds. Returns the parts (BNCs first, then the
    screen: rules and titles)."""
    import lab_instrument as lab
    reg, face_z = back_region(host) if region is None else (region, back_region(host)[1])
    # too packed for the back as built: down lab.BACK_STYLES (slim end tabs,
    # a top lip, a bezel) until the region it leaves holds the grid
    ladder = [s for s in lab.BACK_STYLES if lab.BACK_STYLES.index(s) > lab.BACK_STYLES.index(lab.back_style(host) or "full")]
    while True:
        try:
            groups, titled = layout(group_sockets(sockets), reg, titled=titled)
            break
        except ValueError:
            if region is not None or not ladder:
                raise
            lab.set_back(host, ladder.pop(0))
            reg, face_z = back_region(host)
    out, screen = [], []
    normal = (0.0, 0.0, -1.0)
    for g in groups:
        px, py = KIND_PITCH[g.kind]
        half = (min(LABEL_HALF[0], 0.5 * px - 0.0012), LABEL_HALF[1])
        for sock, (x, y) in zip(g.sockets, g.cells):
            name, text, column, flow = sock[:4]
            extra = {"delay_frames": sock[6]} if len(sock) > 6 and sock[6] else {}
            if g.kind == "speaker":
                y -= 0.003                                   # the clip pair is taller than a socket
            label = {"center_m": [x, y + LABEL_UP + (0.0105 - 0.0087 + 0.003 if g.kind == "speaker" else
                                                     (-0.0012 if g.kind == "rca" else 0.0)), face_z - 0.0002],
                     "half_extent_m": list(half), "normal": list(normal)}
            if g.kind == "rca":
                colour = str(sock[5]).split(":", 1)[1] if ":" in str(sock[5]) else "black"
                out.append(lab.rca_jack(identity, name, x, y, face_z, normal, label=text, carries=column,
                                        flow=flow, colour=colour, label_region=label, **extra))
            elif g.kind == "speaker":
                out += lab.speaker_terminal(identity, name, x, y, face_z, normal, label=text, carries=column,
                                            flow=flow, label_region=label)
            else:
                out.append(lab.bnc_jack(identity, name, x, y, face_z, normal, label=text, carries=column,
                                        flow=flow, label_region=label, **extra))
        gx0, gx1, gy0, gy1 = g.box
        w, h = gx1 - gx0, gy1 - gy0
        cx, cy = 0.5 * (gx0 + gx1), 0.5 * (gy0 + gy1)
        tag = f"screen_{g.key}"
        title_region = None
        if titled:
            title_region = {"center_m": [cx, gy1 - 0.5 * TITLE_H, face_z - 0.0002],
                            "half_extent_m": [0.5 * w - FRAME_PAD, 0.5 * TITLE_H - 0.0004],
                            "normal": list(normal)}
        screen += [
            _rule(identity, f"{tag}_top", (cx, gy1 - 0.5 * RULE_W), (0.5 * w, 0.5 * RULE_W), face_z,
                  g.title if titled else None, title_region),
            _rule(identity, f"{tag}_bottom", (cx, gy0 + 0.5 * RULE_W), (0.5 * w, 0.5 * RULE_W), face_z),
            _rule(identity, f"{tag}_left", (gx0 + 0.5 * RULE_W, cy), (0.5 * RULE_W, 0.5 * h), face_z),
            _rule(identity, f"{tag}_right", (gx1 - 0.5 * RULE_W, cy), (0.5 * RULE_W, 0.5 * h), face_z)]
        if titled:
            # the title strip's own rule under it
            screen.append(_rule(identity, f"{tag}_title_rule", (cx, gy1 - TITLE_H), (0.5 * w, 0.5 * RULE_W),
                                face_z))
    return out + screen
