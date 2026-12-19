"""The woodshop's lumber: what each product it makes draws from stock, and how long the saw takes.

The house's woodshop (manufacture.FABRICATOR["woodshop"]) makes its products from kiln-dried pine studs, the stock of
woodshop.py (8 ft, dressed 1.5 in thick). Each product's cut list is read off the product's own parts: every part of a
wood material is a piece cut from a dressed board of the smallest stock section that holds it (a part wider than the widest
board is a glue-up of boards side by side, a thicker one a lamination of boards), cut to its length, the pieces of one
section packed into 8 ft boards with the saw's kerf between them. The recipe draws those boards (one stock lane per board
size, in boards) and takes the saw's time: each crosscut goes through the board's thickness at the hand saw's feed per
stroke and stroke frequency (woodshop.hand_saw's work edge).

The stock constants are woodshop.py's (importing it compiles laws and takes minutes, so they are written here; the test
asserts they are woodshop.py's own).
"""
from __future__ import annotations

import math

import manufacture

FOOT_M = 0.3048
INCH_M = 0.0254
BOARD_LENGTH_M = 8.0 * FOOT_M                      # woodshop.NOMINAL_STUD_LENGTH_M
KERF_M = 0.0009                                    # woodshop.hand_saw's work edge thickness
FEED_PER_STROKE_M = 0.00030                        # woodshop.hand_saw's work edge: feed_per_stroke_m
STROKE_HZ = 1.2                                    # woodshop.hand_saw's work edge: stroke_frequency_hz
#: dressed board sections (nominal name: thickness m, width m), thin side first
SECTIONS = {"1x4": (0.019, 0.089), "1x6": (0.019, 0.140), "1x8": (0.019, 0.184), "1x10": (0.019, 0.235), "1x12": (0.019, 0.286),
            "2x4": (0.038, 0.089), "2x6": (0.038, 0.140), "2x8": (0.038, 0.184), "2x10": (0.038, 0.235), "2x12": (0.038, 0.286),
            "4x4": (0.089, 0.089)}
#: the materials the parts of a woodshop product are cut from
WOOD = frozenset({"studio-oak", "pine-framing", "door-panel"})
#: a delivery's worth of each board size the shop draws on, in boards (at least two of the biggest job that draws on it)
OPENING_BOARDS = 10.0


def lane(section: str) -> str:
    return f"pine-{section}-8ft"


def _section(thick: float, width: float) -> tuple[str, int, int]:
    """The stock section for a part's cross-section, and the boards side by side and laminated that make it up."""
    for name, (t, w) in sorted(SECTIONS.items(), key=lambda item: item[1][0] * item[1][1]):
        if t >= thick - 1e-9 and w >= width - 1e-9:
            return name, 1, 1
    widest = SECTIONS["2x12"]
    layers = math.ceil(thick / widest[0] - 1e-9)
    return "2x12", math.ceil(width / widest[1] - 1e-9), layers


def cut_list(machine) -> dict[str, list[float]]:
    """{board section: the lengths of the pieces cut from it} for a machine's wood parts."""
    pieces: dict[str, list[float]] = {}
    for part in machine.parts:
        if part.material not in WOOD:
            continue
        thick, width, length = sorted(2.0 * abs(float(x)) for x in part.half_extent_m)
        section, across, layers = _section(thick, width)
        full, rest = divmod(length, BOARD_LENGTH_M)
        lengths = [BOARD_LENGTH_M] * int(full) + ([rest] if rest > 1e-9 else [])
        pieces.setdefault(section, []).extend(lengths * (across * layers))
    return pieces


def boards_needed(lengths) -> int:
    """First-fit decreasing: how many 8 ft boards the pieces cut from, a kerf between pieces."""
    boards: list[float] = []
    for piece in sorted(lengths, reverse=True):
        for i, used in enumerate(boards):
            if used + piece + KERF_M <= BOARD_LENGTH_M + 1e-9:
                boards[i] = used + piece + KERF_M
                break
        else:
            boards.append(piece + KERF_M)
    return len(boards)


def crosscut_seconds(section: str) -> float:
    """One crosscut through a board of this section, thickness-wise, at the hand saw's feed and stroke rate."""
    return SECTIONS[section][0] / FEED_PER_STROKE_M / STROKE_HZ


def recipe(machine) -> dict:
    """The woodshop job for a product: its lumber (boards per size), and the saw's seconds for every crosscut."""
    cuts = cut_list(machine)
    requires = [(lane(section), float(boards_needed(lengths))) for section, lengths in sorted(cuts.items())]
    seconds = sum(crosscut_seconds(section) * len(lengths) for section, lengths in cuts.items())
    return {"seconds": seconds, "requires": requires}


def declare() -> None:
    """Declare the recipe of every product the woodshop makes, and its opening stock of every board size they draw on."""
    import house_parts
    import house_program
    import room_parts

    woodshop = manufacture.FABRICATOR["woodshop"]
    made = {
        "room/stud-wall": room_parts.stud_wall(), "room/hung-door": room_parts.hung_door(),
        "room/egg-crate-baffle": room_parts.egg_crate(), "room/leg-lamp": room_parts.leg_lamp(),
        "furniture/bed": house_parts.bed(), "furniture/bookcase": house_parts.bookcase(),
        "furniture/dining-table": house_parts.dining_table(),
        "furniture/desk-chair": house_program.parlor_seat("desk-chair", .63, upholstery="studio-carpet"),
        "furniture/guest-chair": house_program.parlor_seat("guest-chair", .54, upholstery="studio-carpet"),
        "furniture/office-couch": house_program.parlor_seat("office-couch", min(1.63, 2.0 - .30)),
        "furniture/parlor-settee": house_program.parlor_seat("parlor-settee", 1.44),
        "furniture/sectional-sofa": house_program.sofa(),
    }
    name = next(n for n, identity in manufacture.FABRICATOR.items() if identity == woodshop)
    lanes: dict[str, float] = {}
    for key, machine in made.items():
        job = recipe(machine)
        manufacture.declare_recipe(name, key, seconds=job["seconds"], requires=job["requires"])
        for board, count in job["requires"]:
            lanes[board] = max(lanes.get(board, 0.0), count)
    for board, most in sorted(lanes.items()):
        manufacture.declare_stock(name, board, max(OPENING_BOARDS, 2.0 * most))


declare()
