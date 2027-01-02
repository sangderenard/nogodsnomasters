"""The holodeck's menu as its boards hold it: the file tree (holodeck.menu) read, and each page of it built as a place.

    read(names)     the tree's pages, with a gate for each avatar bay: `names` is what the cards in them say
    entries(pages)  the OS chip's ROM (holodeck_os.run)
    signs(pages)    and its other chip's: the pages' words, as they are written on the walls (holodeck_os.sheet)
    place(pages)    the Place Server's ROM (map_machine.draw): every page as slices of triangles, its entries ahead along +x
"""
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

import holodeck_os as os_chip
import map_machine
import print_labels

FILE = Path(__file__).with_name("holodeck.menu")
BAYS = 4                           # the memory card bays of a Player machine
NOBODY = -1                        # what is shown while no bay has an avatar
OUT = 2.6                          # metres from the middle to a gate
WRAP = 12                          # the most letters in a line over a gate
COLOURS = {os_chip.MENU: (0.20, 0.62, 0.95), os_chip.AVATAR: (1.0, 0.62, 0.16), os_chip.GAME: (0.30, 0.90, 0.45), "back": (0.78, 0.30, 0.30)}
PALE, DARK, FLOOR, LINE = (0.86, 0.90, 0.94), (0.10, 0.11, 0.13), (0.07, 0.08, 0.10), (0.10, 0.24, 0.32)


@dataclass
class Gate:
    title: str
    way: float                     # radians from ahead
    kind: object
    which: float
    bay: int = 0
    back: bool = False


@dataclass
class Page:
    path: str
    title: str
    gates: list = field(default_factory=list)


def read(names=(), file=FILE):
    """The menu's pages, the root first. `names`: what each avatar bay's card says, "" or nothing for one without."""
    lines = [line.split(maxsplit=1) for line in file.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
    found = {}
    for path, rest in lines:
        kind, _, title = rest.partition(" ")
        title = title.strip()
        which = ""
        if kind in ("avatar", "game"):
            which, _, title = title.partition(" ")
        elif kind != "menu":
            raise ValueError(f"{file.name}: {path} is a {kind}, and there is no such thing")
        if path in found:
            raise ValueError(f"{file.name}: two entries at {path}")
        found[path] = (kind, which, title.strip())
    pages = [Page(path, title) for path, (kind, _, title) in found.items() if kind == "menu"]
    number = {page.path: k for k, page in enumerate(pages)}
    if not pages or pages[0].path != "/":
        raise ValueError(f"{file.name} has no root")
    parent = lambda path: path.rpartition("/")[0] or "/"          # noqa: E731
    for page in pages:
        inside = [(path, *what) for path, what in found.items() if path != "/" and parent(path) == page.path]
        if page.path != "/":
            page.gates.append(Gate("BACK", np.pi, os_chip.MENU, number[parent(page.path)], back=True))
        if len(inside) == 1 and inside[0][1] == "avatar":       # a bay each, the first straight ahead
            names = [*names, *[""] * (BAYS - len(names))]
            page.gates += [Gate((name or f"AVATAR {k + 1}").upper(), way, os_chip.AVATAR, k + 1, bay=k + 1)
                           for k, (name, way) in enumerate(zip(names, np.radians((0, -45, 45, 90)), strict=True))]
            continue
        ways = np.radians(32) * (2 * np.arange(len(inside)) - len(inside) + 1)
        if len(inside) > 4:
            raise ValueError(f"{file.name}: {page.path} has more entries than fit ahead of who stands there")
        for (path, kind, which, title), way in zip(inside, ways):
            if kind == "avatar":
                raise ValueError(f"{file.name}: {path} shares its page")
            page.gates.append(Gate(title, way, os_chip.MENU, number[path]) if kind == "menu" else Gate(title, way, os_chip.GAME, float(which)))
    if lost := [p for p in found if p != "/" and parent(p) not in number]:
        raise ValueError(f"{file.name}: {lost} are in no menu")
    return pages


def entries(pages):
    return np.array([(k + 1, np.cos(g.way), np.sin(g.way), g.kind, g.which, g.bay) for k, page in enumerate(pages) for g in page.gates], float).ravel()


def _faces(corners, colour, shines):
    """Quads (n, 4, 3) as triangles of the place."""
    corners = np.asarray(corners, float)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 9)
    return np.column_stack([corners, np.tile((*colour, shines), (len(corners), 1))])


def _box(low, high, colour, shines=0.0):
    low, high = np.asarray(low, float), np.asarray(high, float)
    quads = []
    for k in range(3):
        a, b = (k + 1) % 3, (k + 2) % 3
        for end in (low, high):
            q = np.zeros((4, 3))
            q[:, k] = end[k]
            q[:, a], q[:, b] = np.array([low[a], high[a], high[a], low[a]]), np.array([low[b], low[b], high[b], high[b]])
            quads.append(q)
    return _faces(quads, colour, shines)


def _sign(page, way, bay, foot, colour, text, wrap):
    """A sign as the OS chip's ROM has it (holodeck_os.sheet): `text` in lines of at most `wrap` letters, its foot at `foot`."""
    lines = [""]
    for word in text.split():
        lines[-1:] = [f"{lines[-1]} {word}".strip()] if len(lines[-1]) + len(word) < wrap else [lines[-1], word] if lines[-1] else [word]
    ink, bottom = np.zeros(os_chip.INK), os_chip.INK[0]
    for line in reversed(lines):
        dots = print_labels.bitmap(line)
        left = (ink.shape[1] - dots.shape[1]) // 2
        if left < 0 or bottom < dots.shape[0]:
            raise ValueError(f"{text!r} is too long for a sign")
        ink[bottom - dots.shape[0]:bottom, left:left + dots.shape[1]] = dots
        bottom -= dots.shape[0] + 3
    return np.concatenate([(page, way, bay, foot, *colour, 0.0), ink.ravel()])


def signs(pages):
    """Every page's words: its name ahead, each gate's over the gate, and what an empty page of avatars says."""
    out = []
    for k, page in enumerate(pages, 1):
        out.append(_sign(k, 0.0, 0, 2.7, PALE, page.title, 24))
        out += [_sign(k, g.way, g.bay, 2.16, COLOURS["back" if g.back else g.kind], g.title, WRAP) for g in page.gates]
        if any(g.bay for g in page.gates):
            out.append(_sign(k, 0.0, NOBODY, 1.5, COLOURS[os_chip.AVATAR], "NO AVATAR PLUGGED IN", WRAP))
    return np.concatenate(out)


def _turned(faces, way):
    c, s = np.cos(way), np.sin(way)
    out = faces.copy()
    corners = faces[:, :9].reshape(-1, 3)
    out[:, :9] = np.column_stack([c * corners[:, 0] - s * corners[:, 2], corners[:, 1], s * corners[:, 0] + c * corners[:, 2]]).reshape(-1, 9)
    return out


def _gate(gate):
    colour = np.array(COLOURS["back" if gate.back else gate.kind])
    side = os_chip.WIDE
    arrow = [[(1.0, 0.012, -0.05), (1.0, 0.012, 0.05), (1.75, 0.012, 0.05), (1.75, 0.012, -0.05)],
             [(1.75, 0.012, -0.17), (1.75, 0.012, 0.17), (2.05, 0.012, 0.0), (2.05, 0.012, 0.0)]]
    return _turned(np.concatenate([
        *(_box((OUT - 0.05, 0, z - 0.05), (OUT + 0.05, 2.15, z + 0.05), DARK) for z in (-side, side)),
        _box((OUT - 0.05, 2.15, -side - 0.05), (OUT + 0.05, 2.25, side + 0.05), DARK),
        *(_faces([[(OUT - 0.052, 0, z - 0.012), (OUT - 0.052, 0, z + 0.012), (OUT - 0.052, 2.2, z + 0.012), (OUT - 0.052, 2.2, z - 0.012)]], colour, 1.0) for z in (-side, side)),
        _faces([[(OUT + 0.04, 0, -side), (OUT + 0.04, 0, side), (OUT + 0.04, 2.15, side), (OUT + 0.04, 2.15, -side)]], 0.22 * colour, 1.0),
        _faces(arrow, colour, 1.0)]), gate.way)


def _hall(page):
    """What every gate stands in: a dark floor ruled in metres."""
    far, at = 14.0, np.arange(-12.0, 12.5, 1.0)
    rules = [[(a - 0.01, 0.004, -12), (a - 0.01, 0.004, 12), (a + 0.01, 0.004, 12), (a + 0.01, 0.004, -12)] for a in at]
    rules += [[(-12, 0.004, a - 0.01), (12, 0.004, a - 0.01), (12, 0.004, a + 0.01), (-12, 0.004, a + 0.01)] for a in at]
    return np.concatenate([_faces([[(-far, 0, -far), (far, 0, -far), (far, 0, far), (-far, 0, far)]], FLOOR, 0.0), _faces(rules, LINE, 1.0)])


def place(pages):
    """Every page as the same number of slices, whose head says which bay's avatar it is there for (0: always, -1: while there is none)."""
    built = []
    for page in pages:
        groups = {0: [_hall(page)]}
        for gate in page.gates:
            groups.setdefault(gate.bay, []).append(_gate(gate))
        slices = []
        for bay, parts in groups.items():
            faces = np.concatenate(parts)
            for k in range(0, len(faces), map_machine.SLICE):
                slices.append((bay, faces[k:k + map_machine.SLICE]))
        built.append(slices)
    count = max(map(len, built))
    out = np.zeros((len(pages), count, map_machine.SLICE + 1, map_machine.WIDTH))
    for p, slices in enumerate(built):
        for k, (bay, faces) in enumerate(slices):
            out[p, k, 0, 0], out[p, k, 0, 2], out[p, k, 0, 3] = k, len(faces), bay
            out[p, k, 1:1 + len(faces)] = faces
        # a page of another number of slices replaces what is drawn; one of the same would be mixed with it
        out[p, :, 0, 1] = count + p
    return out
