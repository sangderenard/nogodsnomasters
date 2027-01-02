"""The holodeck's operating system: the program of the chip on the HOLODECK OS board.

It holds the menu (holodeck_menu makes its ROM from the file tree in holodeck.menu) and says which place is served. The belt keeps
whoever is inside in the middle of the room, so a choice is made by walking: every page of the menu is a place with a gate for each
of its entries, and going through one opens it. A page turns its entries to the way they look as it opens.

What is served: below 0 a game that is made up as somebody walks, 0 the hall, 1 the level as the avatar has it round it, 2 and up the menu's pages. A page's words are a picture of
their own, which plays on the walls (`sheet`, to the projector's port for one); its gates are part of the place, for they are gone through.
"""

from math import cos, pi, sin
from struct import pack, unpack

import numpy as np

GATE, WIDE = 2.3, 0.7              # metres to a gate from the middle, and to either side of its own middle
MIDDLE = 0.5                       # a page takes no choice before it has had them this near its middle
QUIET = 2.0                        # seconds without a word from the Player machine, and nobody is plugged in
ENTRY = 6                          # numbers an entry: its page (from 1), the way to it, what it is, which, the bay it needs
MENU, AVATAR, GAME = 0.0, 1.0, 2.0
AVATARS_MAP, PAGES = 1.0, 2.0      # what is served, as above
WALL, DOT = 4.0, 0.025             # metres along a wall, and to a point of the walls' picture
WIDTH, HEIGHT = 640, 120           # its points: once round the four walls, and from the floor to the ceiling
SIGN, INK = 8, (44, 160)           # a sign: its page (from 1), the way to it, its bay, its foot, its colour, 0; then its ink, row by row


def run(menu, awake, place, occupant, bays, bays_came, menu_press, over, elapsed, serves, facing, ready, unheard, written):
    """One turn -> the message to the Place Server and the Treadmill, 1 for the MENU lamp, 1 when the walls are to be written anew;
    then what it keeps: what is served, the way its page faces, whether a choice may be made, how long the bays have been quiet,
    and what page is written on the walls."""
    unheard = 0.0 if bays_came else min(unheard + elapsed, 1e3)
    fitted = unpack("4d", bays) if unheard < QUIET else (0.0,) * 4
    # a game that has had them is `over`: they come to before the menu
    asked, x, _, z = None, *unpack("3d", place)
    if not awake or menu_press or over and serves < 0.0 or serves == AVATARS_MAP and not any(fitted):
        asked = PAGES
    elif serves >= PAGES:
        if x * x + z * z < MIDDLE * MIDDLE:
            ready = 1.0
        elif ready:
            c, s = cos(facing), sin(facing)
            u, v = c * x + s * z, c * z - s * x
            for at in range(0, len(menu), ENTRY * 8):
                page, ahead, aside, kind, which, bay = unpack("6d", menu[at:at + ENTRY * 8])
                if page != serves - 1.0 or bay and not fitted[int(bay) - 1]:
                    continue
                if u * ahead + v * aside > GATE and abs(v * ahead - u * aside) < WIDE:
                    asked = which if kind == GAME else AVATARS_MAP if kind == AVATAR else PAGES + which
                    break
    if asked is not None and (asked != serves or not awake):
        # until the interior is on, the page follows whoever stands there
        serves, facing, ready = asked, unpack("10d", occupant)[3], 0.0
    page = (serves * 16.0 + sum(2.0 ** k for k, bay in enumerate(fitted) if bay)) * 8.0 + facing % (2.0 * pi)
    due = float(bool(awake) and page != written)
    return pack("8d", serves, cos(facing), sin(facing), *fitted, 0.0), float(serves >= PAGES), due, serves, facing, ready, unheard, page if due else written


def along(way):
    """Where on the walls, in metres round them from the corner at +x -z, the way `way` from the middle comes to."""
    c, s, half = cos(way), sin(way), WALL / 2
    m = max(abs(c), abs(s))
    x, z = half * c / m, half * s / m
    return z + half if c == m else WALL + half - x if s == m else 2 * WALL + half - z if -c == m else 3 * WALL + half + x


def sheet(signs, served, facing):
    """The walls' picture: the words of the page that is served, each the way it stands for, and nothing while no page is."""
    serves, _, _, *bays, _ = unpack("8d", served)
    out = np.zeros((HEIGHT, WIDTH, 4))
    for sign in np.frombuffer(signs).reshape(-1, SIGN + INK[0] * INK[1]):
        page, way, bay, foot = sign[:4]
        if page != serves - 1.0 or bay > 0 and not bays[int(bay) - 1] or bay < 0 and any(bays):
            continue
        rows, columns = np.nonzero(sign[SIGN:].reshape(INK))
        at = round(along(facing + way) / DOT) - INK[1] // 2
        out[HEIGHT - round(foot / DOT) - INK[0] + rows, (at + columns) % WIDTH] = *sign[4:7], 1.0
    return pack("4d", WIDTH, HEIGHT, 0.0, 0.0) + out.tobytes()
