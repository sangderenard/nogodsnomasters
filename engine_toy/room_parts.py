"""Framed openings and fixtures for a Machine Sim room."""
import math
from collections import Counter

import numpy as np

import connector_bin as cbin
from light_modifiers import _panel
from light_table_parts import _contact, _machine, _port

AXES = np.eye(3)
UP = (0.0, 1.0, 0.0)
FACE = (0.0, 0.0, 1.0)
ROUGH_WIDTH, ROUGH_HEIGHT = 1.04, 2.18
STUD, CORE, SKIN = 0.038, 0.140, 0.013


def _box(identity, low, high, material, *, axes=AXES, **attributes):
    low, high = np.asarray(low), np.asarray(high)
    return cbin._box(identity, 0.5 * (low + high), 0.5 * (high - low), axes, material, **attributes)


def stud_wall(length=3.36, height=2.84, *, opening_at=1.26, opening_width=ROUGH_WIDTH,
              opening_height=ROUGH_HEIGHT, finish=("utility-plaster", "white-stucco"), service_cut=None):
    """A framed wall along +X, with a clear rough opening from floor level."""
    right = opening_at + opening_width
    if not (2 * STUD < opening_at < right < length - 2 * STUD and 0 < opening_height < height - 0.22):
        raise ValueError("Stud wall opening must leave room for its plates, jamb studs and header")
    m = _machine("stud-wall", "Stud wall", "Double top plate, cut skins and a framed door opening.")
    timber = "pine-framing"
    d = CORE / 2

    def member(name, x0, x1, y0, y1):
        part = _box(f"{m.identity}.{name}", (x0, y0, -d), (x1, y1, d), timber, role="framing")
        m.parts.append(part)
        return part

    header_top = opening_height + 0.16
    header = member("header", opening_at - STUD, right + STUD, opening_height, header_top)
    _port(header, "rough_opening", "door-frame", (opening_at, 0, 0), FACE, opening_width / 2,
          role="door-rough-opening")
    member("plate_upper", 0, length, height - STUD, height)
    member("plate_lower", 0, length, height - 2 * STUD, height - STUD)
    for label, x0, x1, king in (
        ("back", 0, opening_at, opening_at - 2 * STUD),
        ("front", right, length, right + STUD),
    ):
        member(f"sole_{label}", x0, x1, 0, STUD)
        member(f"king_{label}", king, king + STUD, STUD, height - 2 * STUD)
        jack = opening_at - STUD if label == "back" else right
        member(f"jack_{label}", jack, jack + STUD, STUD, opening_height)
        end = 0 if label == "back" else length - STUD
        member(f"end_{label}", end, end + STUD, STUD, height - 2 * STUD)
        for i, x in enumerate(np.arange(x0 + .406, x1 - 3 * STUD, .406)):
            if abs(x - king) > STUD and abs(x - jack) > STUD:
                member(f"stud_{label}_{i}", x, x + STUD, STUD, height - 2 * STUD)
    for i, x in enumerate(np.arange(opening_at + .20, right, .406)):
        member(f"cripple_{i}", x, x + STUD, header_top, height - 2 * STUD)
    for side, material in zip((-1, 1), finish):
        # The short setback at the cut shows the gypsum and the timber end together.
        z0, z1 = sorted((side * d, side * (d + SKIN)))
        for name, x0, x1, y0 in (("behind", 0, opening_at, 0), ("lintel", opening_at, right, opening_height),
                                  ("cut", right, length - .022, 0)):
            sections = [(x0,x1,y0,height)]
            if service_cut is not None:
                a,b,c,e = service_cut
                if x0<a<b<x1 and y0<c<e<height:
                    sections = [(x0,a,y0,height),(b,x1,y0,height),(a,b,y0,c),(a,b,e,height)]
            for k,(left,right_edge,bottom,top) in enumerate(sections):
                suffix = f"_{k}" if len(sections)>1 else ""
                m.parts.append(_box(f"{m.identity}.skin_{side}_{name}{suffix}",
                                    (left,bottom,z0),(right_edge,top,z1),material))
    m.document = {"rough_opening": {"width_m": opening_width, "height_m": opening_height,
                                     "depth_m": CORE + 2 * SKIN, "at_m": [opening_at, 0, 0]}}
    return m


def construction_wall(*, reverse_skins=False):
    """The build-sheet wall fits the house's standard occupied rooms."""
    return stud_wall(height=2.64, finish=("white-stucco","utility-plaster")) if reverse_skins else stud_wall(height=2.64)


def stud_wall_sheet():
    """The build sheet and placement preview use the parts emitted by the wall factory."""
    wall = construction_wall()
    opening = wall.document["rough_opening"]
    parts = [{"part":part["identity"],"at_m":part["reference_position"],"half_m":part["body_half_extent_m"],
              "material":part["material"],"framing":part.get("part_role")=="framing"}
             for part in wall.build_graph()["nodes"]]
    # The loose framing pieces each require two fasteners at both ends.
    framing = [part for part in parts if part["framing"] and
               not part["part"].startswith(("stud-wall.plate_","stud-wall.sole_"))]
    return {"machine":"stud-wall","parts":parts,"materials":dict(Counter(part["material"] for part in parts)),
            "framing_members":[part["part"] for part in framing],
            "framing_fasteners":4*len(framing),
            "required_tool":"screwdriver","rough_opening":opening}


def hung_door(*, width=ROUGH_WIDTH, height=ROUGH_HEIGHT, open_deg=0.0, swing=1, finish_faces=None,
              frame_only=False):
    """Jamb, stops, a hung leaf, hardware and a revolute pose about the hinge pin."""
    if not 0 <= open_deg <= 102:
        raise ValueError("Door angle is outside its hinge travel")
    if swing not in (-1, 1):
        raise ValueError("Door swing must name one face of the frame (-1 or 1)")
    m = _machine("hung-door", "Hung door", "A prehung door ready to seat in a stud wall's rough opening.")
    jamb, depth = .029, CORE / 2 + SKIN
    pin = np.array([jamb + .004, 0, swing * (depth - .014)])
    a = math.radians(swing * open_deg)
    u, y, n = np.array([math.cos(a), 0, math.sin(a)]), np.array(UP), np.array([-math.sin(a), 0, math.cos(a)])
    axes = np.stack((u, y, n))
    span, top, bottom = width - 2 * jamb - .008, height - jamb - .004, .012
    for name, x0, x1, y0 in (("hinge", 0, jamb, 0), ("strike", width - jamb, width, 0),
                            ("head", jamb, width - jamb, height - jamb)):
        m.parts.append(_box(f"{m.identity}.jamb_{name}", (x0, y0, -depth), (x1, height, depth), "door-enamel"))
    _port(m.parts[0], "seat", "door-frame", (0, 0, 0), (0, 0, -1), width / 2, role="door-frame-seat")
    if frame_only:
        m.label = "Framed doorway"
        m.document = {"opening_m": [width, height]}
        return m

    def jamb_box(name, x0, x1, y0, y1, z0, z1, material):
        low, high = sorted((swing*z0, swing*z1))
        m.parts.append(_box(f"{m.identity}.{name}", (x0, y0, low), (x1, y1, high), material))

    for name, x0, x1, y0 in (("hinge", jamb, jamb+.012, 0), ("strike", width-jamb-.012, width-jamb, 0),
                            ("head", jamb, width-jamb, height-jamb-.012)):
        jamb_box(f"stop_{name}", x0, x1, y0, height-jamb, depth-.047, depth-.037, "door-enamel")

    def at(s, h, depth_offset=0.0):
        return pin + u*s + y*h + n*(swing*depth_offset)

    def leaf(name, s, h, z, half, material, **attributes):
        return cbin._box(f"{m.identity}.leaf{name}", at(s, h, z), half, axes, material, **attributes)

    mid = at(span/2, (top+bottom)/2, -.022)
    slab = leaf("", span/2, (top+bottom)/2, -.022, (span/2, (top-bottom)/2, .022), "door-enamel",
                role="door-leaf", joint={"type": "revolute", "axis": [0, -swing, 0],
                                         "origin_offset": (pin-mid).tolist(), "limit_deg": [0, 102],
                                         "value_deg": open_deg, "action": "open"})
    m.parts.append(slab)
    if finish_faces is not None:
        for side, finish in zip((-1, 1), finish_faces, strict=True):
            m.parts.append(leaf(f".skin_{side}", span/2, (top+bottom)/2, -.022+swing*side*.0221,
                                (span/2, (top-bottom)/2, .0001), finish, role="door-finish"))
    for sign in (-1, 1):
        for k, (h, half_h) in enumerate(((.58, .34), (1.51, .34))):
            m.parts.append(leaf(f".panel_{sign}_{k}", span/2, h, -.022+sign*.023,
                                (span*.30, half_h, .002),
                                "door-panel" if finish_faces is None else finish_faces[(swing*sign+1)//2]))
        for name, z, half in (("rose", -.022+sign*.025, (.024, .024, .004)),
                              ("lever", -.022+sign*.064, (.050, .008, .009))):
            m.parts.append(leaf(f".{name}_{sign}", span-.11, 1.04, z, half, "gold-plate"))
    m.parts.append(leaf(".latch", span+.003, 1.04, -.022, (.007, .007, .007), "nickel-plate"))
    jamb_box("strike", width-jamb-.002, width-jamb+.002, 1.005, 1.075, depth-.041, depth-.008, "nickel-plate")
    for i, h in enumerate((.23, 1.06, height-.24)):
        m.parts.append(cbin._lathe(f"{m.identity}.pin_{i}", pin+y*(h-.038), UP,
                                   [(0, .006), (.076, .006)], "nickel-plate", role="hinge"))
        m.parts.append(leaf(f".hinge_leaf_{i}", .025, h, -.004, (.024, .037, .002), "nickel-plate"))
        jamb_box(f"jamb_hinge_{i}", jamb-.024, jamb+.004, h-.037, h+.037, depth-.016, depth-.012, "nickel-plate")
    for part in m.parts:
        if part is not slab and part.identity.startswith(slab.identity + "."):
            m.lines.append(_contact(f"{part.identity}.fastened", slab.identity, part.identity))
    m.document = {"opening_m": [width, height], "swing": swing, "poses_deg": {"closed": 0, "ajar": 22, "open": 86}}
    if finish_faces is not None:
        m.document["back_front_finish"] = list(finish_faces)
    return m


def glass_door(open_deg=0.0, swing=1):
    """A hung door whose leaf is one clear glass light, framed like `hung_door`."""
    door = hung_door(open_deg=open_deg, swing=swing)
    door.parts = [p for p in door.parts if ".panel_" not in p.identity]
    door.lines = [line for line in door.lines if ".panel_" not in line.identity]
    for p in door.parts:
        if p.part_role == "door-leaf":
            p.material = "clear-glass"
    return door


def egg_crate(width=.58, height=.40, *, material="acoustic-felt"):
    """Recessed cells in a wall absorber, with a fabric-covered backing."""
    m = _machine("egg-crate", "Egg-crate baffle", "An acoustic wall baffle with open relief cells.")
    m.parts.append(_box("egg-crate.back", (-width/2, -height/2, 0), (width/2, height/2, .018), material))
    for i, x in enumerate(np.linspace(-width/2+.008, width/2-.008, 10)):
        m.parts.append(_box(f"egg-crate.vertical_{i}", (x-.008, -height/2, .018),
                            (x+.008, height/2, .074), material))
    for i, y in enumerate(np.linspace(-height/2+.008, height/2-.008, 7)):
        m.parts.append(_box(f"egg-crate.horizontal_{i}", (-width/2, y-.008, .018),
                            (width/2, y+.008, .067), material))
    return m


def leg_lamp():
    """Table lamp with a mesh stocking, heeled shoe and fringed golden shade."""
    import tungsten_head_law

    m = _machine("leg-lamp", "Leg lamp", "A fringed gold shade on a stocking-covered sculpted lamp base.")
    ident = m.identity
    m.parts.append(_box(f"{ident}.plinth", (-.14, 0, -.12), (.14, .027, .26), "door-panel"))
    leg = [(0.15, .043), (.22, .038), (.29, .047), (.38, .066), (.48, .072), (.57, .063),
           (.65, .056), (.70, .064), (.77, .078), (.87, .095), (.94, .104), (1.01, .104)]
    m.parts.append(cbin._lathe(f"{ident}.leg", (0, 0, 0), UP, leg, "lamp-leg-ivory", segments=64))
    # The shoe's sole rises at the heel. Its toe and its fine heel are separate forms.
    shoe = cbin._keyed(f"{ident}.pump", (0, .085, 0), np.array(FACE), np.array([1, 0, 0]),
                     [(-.05,.045,.047,.018,.015), (.016,.050,.06,.016,.015),
                      (.092,.055,.032,.018,.014), (.174,.043,.022,.016,.012), (.217,.018,.012,.006,.005)],
                     "pvc-insulation")
    m.parts.extend((shoe, cbin._lathe(f"{ident}.heel", (0,.028,-.035), UP,
                                     [(0,.009),(.025,.011),(.115,.022)], "pvc-insulation", segments=24)))
    # Two opposing helices follow the profile, leaving diamond openings in the mesh stocking.
    heights = np.linspace(leg[0][0]+.016, leg[-1][0]-.01, 80)
    radii = np.interp(heights, [p[0] for p in leg], [p[1] for p in leg]) + .001
    for side in (-1, 1):
        for k in range(20):
            theta = 2*math.pi*k/20 + side*12.8*(heights-heights[0])
            points = np.column_stack((radii*np.cos(theta), heights, radii*np.sin(theta)))
            m.parts.append(cbin._tube(f"{ident}.fishnet_{side}_{k}", points, .00086, "black-nylon", sides=5))
    profile = [(1.00,.264),(1.085,.215),(1.19,.173),(1.30,.147)]
    segments = 24
    rings = [[np.array([r*math.cos(t), h, r*math.sin(t)]) for t in np.linspace(0,2*math.pi,segments,endpoint=False)]
             for h,r in profile]
    for k in range(segments):
        next_k = (k+1) % segments
        for j, (lo, hi) in enumerate(zip(rings, rings[1:])):
            m.parts.append(_panel(f"{ident}.shade_{k}_{j}", lo[k], hi[k], hi[next_k], lo[next_k],
                                  "lamp-shade-gold" if k%2 else "lamp-shade-amber", role="lamp-shade"))
        rim = rings[0][k]
        for sub in range(3):
            p = rim + (rings[0][next_k]-rim)*sub/3
            m.parts.append(cbin._tube(f"{ident}.fringe_{k}_{sub}", [p, p-np.array([0,.054+(sub%2)*.009,0])],
                                      .0021,"black-nylon",sides=6,role="fringe"))
    for h,r in (profile[0],profile[-1]):
        rim = [(r*math.cos(t),h,r*math.sin(t)) for t in np.linspace(0,2*math.pi,65)]
        m.parts.append(cbin._tube(f"{ident}.binding_{h}", rim, .004, "gold-plate", sides=8))
    filament = cbin._lathe(f"{ident}.filament", (0,1.055,0), UP, [(0,.010),(.024,.012),(.031,0)],
                           "tungsten-filament", role="emitter",
                           emitter={"profile":"tungsten_2800k","light_group":"leg-lamp",
                                    "column":"light_relative","colour_column":"colour_k"},
                           law={"module":"tungsten_head_law","stages":["lamp_port","lamp","beam"],
                                "rows":"step","params":tungsten_head_law.params(rated_w=60)})
    m.parts.append(filament)
    _port(m.parts[0],"power","mains",(.06,.019,.03),FACE,.008,role="tungsten-supply")
    m.document = {"power_at":[.06,.019,.03],"lamp_rated_w":60}
    return m


ROOM_PARTS = {"stud-wall": stud_wall, "hung-door": hung_door, "egg-crate-baffle": egg_crate, "leg-lamp": leg_lamp}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

# the woodshop frames the walls and hangs the doors; the egg-crate baffle and leg lamp are its small work
manufacture.declare_catalogue("room", ROOM_PARTS, make="Studio", version="1", lot="kiln-dried-pine-1", batch="0",
                              made_by=manufacture.FABRICATOR["woodshop"])
