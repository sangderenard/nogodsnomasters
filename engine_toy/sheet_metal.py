"""Develop the lab case's selected hull into cut and bend operations, in metres."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, field
from math import atan2, cos, hypot, isfinite, pi, radians, sin
from random import Random
from xml.etree.ElementTree import Element, SubElement, tostring

import fab_chips
import fab_kpath
import fasteners
import lab_instrument as lab
import numpy as np
import pcb
from mesh_primitives import _rounded_rect_contour
from machines import MachinePart


Point = tuple[float, float]


@dataclass(frozen=True)
class Bend:
    line_m: tuple[Point, Point]
    angle_deg: float
    inside_radius_m: float
    allowance_m: float


@dataclass(frozen=True)
class Drill:
    center_m: Point
    diameter_m: float
    source: str


@dataclass(frozen=True)
class SpindlePass:
    hole: int
    tool_id: int
    operation: str
    depth_m: float
    feed_m_s: float
    thread: str | None = None


@dataclass(frozen=True)
class Vent:
    face: str
    center_m: Point  # Along the flat face and from the front edge toward the back.
    size_m: Point


@dataclass(frozen=True)
class Pattern:
    part: str
    material: str
    thickness_m: float
    outline_m: tuple[Point, ...]
    cutouts_m: tuple[tuple[Point, ...], ...] = ()
    drills: tuple[Drill, ...] = ()
    bends: tuple[Bend, ...] = ()

    def to_data(self):
        return asdict(self)

    def svg(self):
        """A dimensioned view of the cut, drill and bend layers of this blank."""
        low_x, low_y = (min(p[axis] for p in self.outline_m) for axis in (0,1))
        high_x, high_y = (max(p[axis] for p in self.outline_m) for axis in (0,1))
        width, height = (high_x-low_x)*1000, (high_y-low_y)*1000
        root = Element("svg", xmlns="http://www.w3.org/2000/svg", width=f"{width+4:g}mm",
                       height=f"{height+4:g}mm", viewBox=f"-2 -2 {width+4:g} {height+4:g}")
        SubElement(root,"title").text = self.part
        cut = SubElement(root,"g",id="cut",fill="none",stroke="#172930",attrib={"stroke-width":".25"})
        drill = SubElement(root,"g",id="drill",fill="none",stroke="#a12c27",attrib={"stroke-width":".25"})
        bend = SubElement(root,"g",id="bend",fill="none",stroke="#386ba5",
                          attrib={"stroke-width":".22","stroke-dasharray":"2 1"})

        def uv(point):
            return (point[0]-low_x)*1000, (high_y-point[1])*1000

        for contour in (self.outline_m,*self.cutouts_m):
            SubElement(cut,"polygon",points=" ".join(f"{x:.5f},{y:.5f}" for x,y in map(uv,contour)))
        for hole in self.drills:
            x,y = uv(hole.center_m)
            SubElement(drill,"circle",cx=f"{x:.5f}",cy=f"{y:.5f}",r=f"{500*hole.diameter_m:.5f}")
        for fold in self.bends:
            (ax,ay),(bx,by) = map(uv,fold.line_m)
            SubElement(bend,"line",x1=f"{ax:.5f}",y1=f"{ay:.5f}",x2=f"{bx:.5f}",y2=f"{by:.5f}")
        return tostring(root,encoding="unicode")


@dataclass(frozen=True)
class _Face:
    segment: int
    start: float
    end: float
    a: Point
    b: Point
    outward: Point

    def coordinates(self, x, y):
        dx, dy = x-self.a[0], y-self.a[1]
        nx, ny = self.outward
        return self.start - dx*ny + dy*nx, -(dx*nx + dy*ny)


@dataclass(frozen=True)
class _Return:
    identity: str
    a: float
    b: float
    free_edge: float
    tangent: float
    setback: float
    allowance: float
    face: _Face
    leg: float
    relief: float


@dataclass(frozen=True)
class _CoverBore:
    part: str
    segment: int | None
    along: float
    axial: float


@dataclass(frozen=True)
class CasePatterns:
    cover: Pattern
    bottom: Pattern
    front: Pattern
    back: Pattern
    rack_brackets: tuple[Pattern, ...]
    cover_windows_m: tuple[tuple, ...]
    cover_parts: tuple[MachinePart, ...] = field(repr=False,compare=False)
    cover_returns: tuple[_Return, ...] = field(repr=False,compare=False)
    cover_bores: tuple[_CoverBore, ...] = field(repr=False,compare=False)


@dataclass(frozen=True)
class CutSheet:
    pattern: Pattern
    cycle_s: float
    spindle_passes: tuple[SpindlePass, ...] = ()


@dataclass(frozen=True)
class SheetStock:
    material: str
    thickness_m: float
    size_m: Point


@dataclass(frozen=True)
class FormedCover:
    identity: str
    stock_key: str
    blank: CutSheet
    bending_s: float
    parts: tuple[MachinePart, ...]
    cracked_bends: tuple[int, ...] = ()


@dataclass(frozen=True)
class CutPanel:
    identity: str
    stock_key: str
    blank: CutSheet
    parts: tuple[MachinePart, ...]
    fabrication_key: str = ""


@dataclass(frozen=True)
class _MotionPhase:
    name: str
    tape: np.ndarray
    origin: tuple[float, ...]


def _rect(left, bottom, right, top):
    return ((left,bottom), (right,bottom), (right,top), (left,top))


def _allowance(radius, thickness, k_factor, angle_deg):
    return radians(angle_deg)*(radius + k_factor*thickness)


def _develop(wrapper, k_factor):
    attrs = wrapper.attributes
    path, thickness = attrs["sheet_path_m"], attrs["sheet_thickness_m"]
    depth = 2*attrs["sheet_half_length_m"]
    bends = {start: (end, outer, angle) for start,end,outer,angle in attrs["sheet_bends"]}
    faces, folds = [], []
    offset, i = 0., 0
    while i < len(path)-1:
        if i in bends:
            end, outer, angle = bends[i]
            inside = outer-thickness
            allowance = _allowance(inside,thickness,k_factor,angle)
            center = offset + allowance*.5
            folds.append(Bend(((center,0.),(center,depth)),angle,inside,allowance))
            i = end
            offset += allowance
        else:
            a, b = path[i:i+2]
            dx, dy = b[0]-a[0], b[1]-a[1]
            length = hypot(dx,dy)
            faces.append(_Face(i,offset,offset+length,tuple(a),tuple(b),(dy/length,-dx/length)))
            i += 1
            offset += length
    return faces, folds, offset, depth


def _return_tabs(machine, wrapper, faces, depth, thickness, k_factor, inside):
    tabs = []
    setback = inside + thickness
    allowance = _allowance(inside,thickness,k_factor,90.)
    tangent = depth-setback
    wx, wy, _ = wrapper.position
    flanges = [part for part in machine.parts if part.attributes.get("hull") == "wrapper-flange"]
    # The top flange occupies its full leg depth. End the side returns below
    # its lower edge with stock clearance so the tabs cannot cross after bending.
    side_top = min((p.position[1]-p.half_extent_m[1]-thickness for p in flanges
                    if "_top" in p.identity.rsplit(".",1)[-1]),default=float("inf"))
    for flange in flanges:
        suffix = flange.identity.rsplit(".",1)[-1]
        x, y, _ = flange.position
        hx, hy, _ = flange.half_extent_m
        if "_top" in suffix:
            face = next(f for f in faces if f.outward[1] > .99)
            edge = ((x-hx-wx,y-wy),(x+hx-wx,y-wy))
            leg = 2*hy
        else:
            sign = 1. if x > wx else -1.
            face = next(f for f in faces if sign*f.outward[0] > .99)
            edge = ((x-wx,y-hy-wy),(x-wx,min(y+hy,side_top)-wy))
            leg = 2*hx
        start, end = sorted(face.coordinates(*p)[0] for p in edge)
        relief = thickness
        start = max(start,face.start+relief)
        end = min(end,face.end-relief)
        if end <= start or leg < setback:
            raise ValueError(f"{flange.identity}: selected stock and radius leave no return")
        tabs.append(_Return(flange.identity,start,end,tangent+allowance+leg-setback,tangent,
                            setback,allowance,face,leg,relief))
    return sorted(tabs,key=lambda tab: tab.a)


def _cover(machine, wrapper, k_factor, inside, vents):
    attrs = wrapper.attributes
    wx, wy, wz = wrapper.position
    thickness = attrs["sheet_thickness_m"]
    faces, folds, width, depth = _develop(wrapper,k_factor)
    tabs = _return_tabs(machine,wrapper,faces,depth,thickness,k_factor,inside)
    rear = [(0.,depth)]
    for tab in tabs:
        rear.extend(((tab.a-tab.relief,depth),(tab.a-tab.relief,tab.tangent),(tab.a,tab.tangent),
                     (tab.a,tab.free_edge),(tab.b,tab.free_edge),(tab.b,tab.tangent),
                     (tab.b+tab.relief,tab.tangent),(tab.b+tab.relief,depth)))
        line = tab.tangent + .5*tab.allowance
        folds.append(Bend(((tab.a,line),(tab.b,line)),90.,inside,tab.allowance))
    rear.append((width,depth))
    outline = ((0.,0.),(width,0.),*reversed(rear))
    drills, bores = [], []
    for part in machine.parts:
        hull = part.attributes.get("hull")
        if hull not in ("wrapper-screw","shell-screw","wrapper-tap"):
            continue
        if hull == "wrapper-tap" and "slide_tap" not in part.attributes:
            # The nut behind a slide tap shares the tap's physical hole.
            continue
        x,y,z = part.position
        axis = part.attributes["drum_axis"]
        diameter = 2*part.attributes["drum_radius_m"] if "slide_tap" in part.attributes else (
            fasteners.spec(part.attributes["fastener"]["thread"])[0])
        if axis[2] < -.9:
            placements = []
            for tab in tabs:
                u, leg = tab.face.coordinates(x-wx,y-wy)
                v = tab.tangent + tab.allowance + leg - tab.setback
                if tab.a <= u <= tab.b and tab.tangent <= v <= tab.free_edge:
                    placements.append((leg,u,v,tab))
            if not placements:
                raise ValueError(f"{part.identity}: mounting hole misses its rear return")
            leg,u,v,tab = min(placements,key=lambda placement: placement[0])
            bores.append(_CoverBore(tab.identity,None,leg-tab.setback,u-(tab.a+tab.b)*.5))
        else:
            # A bezel can also have two underside returns with the same normal.
            matches = [(distance,u,face) for face in faces
                       if sum(a*b for a,b in zip(axis,face.outward)) > .9
                       for u,distance in [face.coordinates(x-wx,y-wy)]
                       if face.start <= u <= face.end]
            if not matches:
                raise ValueError(f"{part.identity}: mounting hole is off the developed face")
            _,u,face = min(matches,key=lambda pair: abs(pair[0]))
            v = wz + depth*.5 - z
            bores.append(_CoverBore(wrapper.identity,face.segment,u-face.start,z-wz))
        drills.append(Drill((u,v),diameter,part.identity))

    cutouts, windows = [], []
    normals = {"right": (1.,0.), "top": (0.,1.), "left": (-1.,0.)}
    for vent in vents:
        face = next(f for f in faces if sum(a*b for a,b in zip(f.outward,normals[vent.face])) > .99)
        x,y = vent.center_m
        w,h = vent.size_m
        a,b,c,d = x-w*.5,y-h*.5,x+w*.5,y+h*.5
        if (w <= 0 or h <= 0 or not thickness <= a < c <= face.end-face.start-thickness or
                not thickness <= b < d <= depth-inside-2*thickness):
            raise ValueError(f"{vent.face} vent overlaps a bend or leaves the sheet")
        bounds = a+face.start,b,c+face.start,d
        if any(bounds[0] < old[2][0] and bounds[2] > old[0][0] and
               bounds[1] < old[2][1] and bounds[3] > old[0][1] for old in cutouts):
            raise ValueError("Vent openings overlap")
        if any(bounds[0]-hole.diameter_m*.5 < hole.center_m[0] < bounds[2]+hole.diameter_m*.5 and
               bounds[1]-hole.diameter_m*.5 < hole.center_m[1] < bounds[3]+hole.diameter_m*.5 for hole in drills):
            raise ValueError("Vent overlaps a mounting hole")
        cutouts.append(_rect(*bounds))
        windows.append((face.segment,a,c,depth*.5-d,depth*.5-b))
    return (Pattern(wrapper.identity,"steel-plate",thickness,outline,tuple(cutouts),tuple(drills),tuple(folds)),
            tuple(windows),tuple(tabs),tuple(bores))


def _panel_mounts(machine, face, origin, outline, windows, drills=()):
    """Project the actual hardware's apertures into the developed panel frame."""
    cuts = list(windows)
    holes = list(drills)

    def box(center, half):
        return (center[0]-half[0], center[1]-half[1], center[0]+half[0], center[1]+half[1])

    def enclosed(points, boundary):
        polygon = np.asarray(boundary)
        edges = np.roll(polygon,-1,axis=0)-polygon
        offsets = np.asarray(points)[:,None]-polygon
        sides = edges[:,0]*offsets[:,:,1]-edges[:,1]*offsets[:,:,0]
        return bool(np.all(sides > 0.) or np.all(sides < 0.))

    existing = tuple(cuts)
    bounds = [(min(x for x,y in cut),min(y for x,y in cut),max(x for x,y in cut),max(y for x,y in cut))
              for cut in existing]
    bounds.extend(box(hole.center_m,(hole.diameter_m*.5,)*2) for hole in holes)
    for part in machine.parts:
        mount = part.attributes.get("panel_mount", {})
        if mount.get("face") != face:
            continue
        center = part.position[0]-origin[0], part.position[1]-origin[1]
        diameter = mount.get("drill_m")
        half = tuple(mount["window_half_m"]) if diameter is None else (diameter*.5,)*2
        if len(half) != 2 or not all(isfinite(n) and n > 0. for n in half):
            raise ValueError(f"{part.identity}: invalid panel aperture")
        a,b,c,d = box(center,half)
        window = _rect(a,b,c,d)
        if any(window == cut or enclosed(window,cut) for cut in existing):
            continue
        if not enclosed(window,outline):
            raise ValueError(f"{part.identity}: aperture crosses the {face} panel edge")
        if any(a <= x1 and c >= x0 and b <= y1 and d >= y0 for x0,y0,x1,y1 in bounds):
            raise ValueError(f"{part.identity}: aperture overlaps another cut on the {face} panel")
        if diameter is None:
            cuts.append(window)
        else:
            holes.append(Drill(center,diameter,part.identity))
        bounds.append((a,b,c,d))
    return tuple(cuts), tuple(holes)


def case_patterns(machine, *, k_factor, return_radius_m, vents=(), front_cutouts=(), back_cutouts=(),
                  rack_return_m=.018):
    """Develop the selected case, including the actual back style and rack holes.

    Panel cutouts use the panel centre as origin and accept explicit contours
    from the panel designer. Recorded front openings and back screws are read
    from the selected case. Stock and bend calibration are supplied by the job.
    """
    if not 0 <= k_factor <= 1 or not isfinite(return_radius_m) or return_radius_m <= 0:
        raise ValueError("Set the stock's K factor and a positive return radius")
    hull = {p.attributes["hull"]:p for p in machine.parts
            if p.attributes.get("hull") in ("wrapper","bottom-pan","front-panel","back-panel")}
    cover, windows, tabs, bores = _cover(machine,hull["wrapper"],k_factor,return_radius_m,vents)
    bottom,front,back = (hull[name] for name in ("bottom-pan","front-panel","back-panel"))
    bx,_,bz = bottom.half_extent_m
    pan = Pattern(bottom.identity,"aluminium",2*bottom.half_extent_m[1],_rect(-bx,-bz,bx,bz))
    rack = front.attributes.get("rack")
    cx,cy,fx,fy = rack["case_front_m"] if rack else (*front.position[:2],*front.half_extent_m[:2])
    front_outline = tuple(_rounded_rect_contour(fx,fy,front.attributes["loft_radius_m"],8)[0])
    holes = front.attributes.get("loft_hole_m", ())
    if holes and not isinstance(holes[0],(list,tuple)):
        holes = [holes]
    front_windows = tuple(tuple((x+du+front.position[0]-cx,y+dv+front.position[1]-cy)
                                for x,y in _rounded_rect_contour(w,h,r,8)[0]) for du,dv,w,h,r in holes)
    cuts, drills = _panel_mounts(machine,"front",(cx,cy),front_outline,front_windows+tuple(front_cutouts))
    nose = Pattern(front.identity,"aluminium",lab.SHEET,front_outline,cuts,drills)
    hx,hy,hz = back.half_extent_m
    holes = tuple(Drill((p.position[0]-back.position[0],p.position[1]-back.position[1]),
                        fasteners.spec(p.attributes["fastener"]["thread"])[0],p.identity)
                  for p in machine.parts if p.attributes.get("hull") == "wrapper-screw")
    back_outline = _rect(-hx,-hy,hx,hy)
    cuts, drills = _panel_mounts(machine,"back",back.position[:2],back_outline,back_cutouts,holes)
    rear = Pattern(back.identity,"aluminium",2*hz,back_outline,cuts,drills)
    brackets = []
    if rack:
        thickness = lab.SHEET
        allowance = _allowance(return_radius_m,thickness,k_factor,90.)
        setback = return_radius_m + thickness
        if rack_return_m <= setback:
            raise ValueError("Rack bracket return must extend past its bend")
        for sign in (-1,1):
            screws = [p for p in machine.parts if p.attributes.get("service_fastener") == "rack"
                      and sign*(p.position[0]-cx)>0]
            if not screws:
                continue
            outer = front.position[0] + sign*front.half_extent_m[0]
            tangent = sign*(outer-cx)-fx-setback
            height = front.half_extent_m[1]
            bend = Bend(((tangent+allowance*.5,-height),(tangent+allowance*.5,height)),
                        90.,return_radius_m,allowance)
            drills = tuple(Drill((sign*(outer-p.position[0]),p.position[1]-cy),
                                 fasteners.spec(p.attributes["fastener"]["thread"])[0],p.identity) for p in screws)
            if any(hole.center_m[0]+hole.diameter_m*.5 >= tangent for hole in drills):
                raise ValueError("Rack screw lands in the bracket bend")
            length = tangent + allowance + rack_return_m - setback
            brackets.append(Pattern(f"{machine.identity}.rack_bracket_{'left' if sign < 0 else 'right'}",
                                    "aluminium",thickness,_rect(0.,-height,length,height),drills=drills,bends=(bend,)))
    cover_parts = (hull["wrapper"],*(p for p in machine.parts if p.attributes.get("hull") == "wrapper-flange"))
    return CasePatterns(cover,pan,nose,rear,tuple(brackets),windows,deepcopy(cover_parts),tabs,bores)


def rack_bracket_parts(front, patterns):
    """Seat the developed rack ears around the removable case-width front."""
    for pattern in patterns.rack_brackets:
        sign = -1 if pattern.part.endswith("_left") else 1
        bend, = pattern.bends
        radius = bend.inside_radius_m + pattern.thickness_m*.5
        tangent = bend.line_m[0][0]-bend.allowance_m*.5
        return_end = max(x for x,_ in pattern.outline_m)-tangent-bend.allowance_m+bend.inside_radius_m+pattern.thickness_m
        height = max(y for _,y in pattern.outline_m)
        path = [(0.,0.),(tangent,0.)]
        path.extend((tangent+radius*sin(radians(angle)),radius*(1-cos(radians(angle))))
                    for angle in (15,30,45,60,75,90))
        path.append((tangent+radius,return_end))
        x,y,z = front.position
        yield MachinePart(pattern.part,"structural-member",(x+sign*front.half_extent_m[0],y,z),
                          (tangent+radius,height,return_end), material=pattern.material, part_role="rack-bracket",
                          attributes={"shape":"folded-sheet","sheet_path_m":path,
                                      "sheet_thickness_m":pattern.thickness_m,"sheet_half_length_m":height,
                                      "sheet_u":[-sign,0,0],"sheet_v":[0,0,-1],"sheet_axis":[0,1,0],
                                      "sheet_bores_m":[[0,*hole.center_m,hole.diameter_m*.5,0.]
                                                       for hole in pattern.drills]})


def _stock_origin(pattern, stock):
    if (stock.material != pattern.material or not isfinite(stock.thickness_m) or
            abs(stock.thickness_m-pattern.thickness_m) > 1e-9):
        raise ValueError("Stock or laser parameters do not match the job")
    origin = tuple(min(p[i] for p in pattern.outline_m) for i in (0,1))
    if (len(stock.size_m) != 2 or not all(isfinite(edge) and edge > 0 for edge in stock.size_m) or
        any(max(p[i] for p in pattern.outline_m)-origin[i] > stock.size_m[i] for i in (0,1))):
        raise ValueError("Cut pattern is larger than the stock")
    return origin


#: the cutter's etch mode: after the cut the same job marks the blank with the house logo in a second pass at this fraction
#: of the cut power (the laser's second tool setting on the same tape): too weak to cut, enough to mark. The unit code is
#: not on the tape: the unit's serial is issued when the job is done, and the mark of its code is drawn from the receipt.
ETCH_POWER_FRACTION = 0.08
ETCH_LOGO_M = 0.008                     # the logo's box, a side
ETCH_KEEPOUT_M = 0.003                  # clear of a cut, a hole or a bend, around the logo's box

#: the house logo in a unit box: a ring of the box's edge and an S inside it, as laser strokes (each a list of points)
ETCH_LOGO = (
    [(0., 0.), (1., 0.), (1., 1.), (0., 1.), (0., 0.)],
    [(.78, .78), (.22, .78), (.22, .52), (.78, .48), (.78, .22), (.22, .22)],
)


def _inside(point, polygon):
    x, y = point
    hit = False
    for (ax, ay), (bx, by) in zip(polygon, (*polygon[1:], polygon[0])):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


def _segment_distance(point, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    k = 0. if length2 == 0. else max(0., min(1., ((point[0] - ax) * dx + (point[1] - ay) * dy) / length2))
    return hypot(point[0] - ax - k * dx, point[1] - ay - k * dy)


def etch_site(pattern, size=ETCH_LOGO_M, keepout=ETCH_KEEPOUT_M):
    """The lower left corner of the first place on the flat blank where the logo's box clears the outline, every cutout, every
    hole and every bend line by `keepout` (searched in rows from the lower left, on a grid of the box); None when none does."""
    xs, ys = zip(*pattern.outline_m)
    step = size + keepout
    corners = ((0., 0.), (size, 0.), (size, size), (0., size))
    contours = [*pattern.cutouts_m, pattern.outline_m]
    y = min(ys) + keepout
    while y + size <= max(ys) - keepout:
        x = min(xs) + keepout
        while x + size <= max(xs) - keepout:
            box = [(x + cx, y + cy) for cx, cy in corners]
            clear = all(_inside(corner, pattern.outline_m) for corner in box)
            clear = clear and not any(_inside(corner, cut) for cut in pattern.cutouts_m for corner in box)
            centre = (x + size * .5, y + size * .5)
            reach = size * .71 + keepout
            clear = clear and all(_segment_distance(centre, a, b) > reach
                                  for contour in contours for a, b in zip(contour, (*contour[1:], contour[0])))
            clear = clear and all(hypot(centre[0] - d.center_m[0], centre[1] - d.center_m[1]) > reach + d.diameter_m * .5
                                  for d in pattern.drills)
            clear = clear and all(_segment_distance(centre, *bend.line_m) > reach + bend.allowance_m * .5
                                  for bend in pattern.bends)
            if clear:
                return (x, y)
            x += step
        y += step
    return None


def laser_tape(pattern, *, stock_size_m, stock_material, stock_thickness_m, speed, acceleration, power, serial=0):
    """Kpath laser movements for an in-game sheet. Cut inner contours before releasing the blank, then (etch mode) mark the
    blank with the house logo at ETCH_POWER_FRACTION of the cut power, in a second pass of the same job."""
    if not 0 < power <= 1 or not isfinite(speed) or not isfinite(acceleration) or speed <= 0 or acceleration <= 0:
        raise ValueError("Stock or laser parameters do not match the job")
    origin = _stock_origin(pattern,SheetStock(stock_material,stock_thickness_m,stock_size_m))
    tape = fab_kpath.Tape(("x","y"),(0.,0.),serial=serial)
    laser = 3  # Nodus kpath ToolMode::Laser.

    def move(point):
        tape.move({"x":point[0]-origin[0],"y":point[1]-origin[1]},speed,acceleration)

    def etch():
        # the second pass, at low power, while the blank is still held in the sheet (the outline's cut releases it)
        site = etch_site(pattern)
        if site is None:
            return
        for stroke in ETCH_LOGO:
            tape.set_tool(mode=fab_kpath.TOOL_OFF,power=0.)
            move((site[0]+stroke[0][0]*ETCH_LOGO_M,site[1]+stroke[0][1]*ETCH_LOGO_M))
            tape.set_tool(mode=laser,power=power*ETCH_POWER_FRACTION)
            for ux,uy in stroke[1:]:
                move((site[0]+ux*ETCH_LOGO_M,site[1]+uy*ETCH_LOGO_M))

    for path in (*pattern.cutouts_m,pattern.outline_m):
        if path is pattern.outline_m:
            etch()
        tape.set_tool(mode=fab_kpath.TOOL_OFF,power=0.)
        move(path[0])
        tape.set_tool(mode=laser,power=power)
        for point in (*path[1:],path[0]):
            move(point)
    tape.set_tool(mode=fab_kpath.TOOL_OFF,power=0.)
    tape.move({"x":0.,"y":0.},speed,acceleration)
    tape.event(1)
    return tape.pack()


def spindle_tape(pattern, passes, *, clearance_m, acceleration, power, serial=0):
    """Machine drilled holes on the clamped blank, in the laser's XY coordinates.

    The controller drives the spindle in turns during a rigid tap. The down
    and spindle axes share the same interpolation, including the withdrawal.
    """
    if (not isfinite(clearance_m) or clearance_m <= 0 or
            not isfinite(acceleration) or acceleration <= 0 or not 0 < power <= 1):
        raise ValueError("Set positive spindle clearance and acceleration, and power in (0, 1]")
    passes = tuple(passes)
    origin = tuple(min(p[i] for p in pattern.outline_m) for i in (0,1))
    tape = fab_kpath.Tape(("x","y","down","spindle_turns"),(0.,0.,-clearance_m,0.),serial=serial)
    drilled = set()
    for cut in passes:
        if (not 0 <= cut.hole < len(pattern.drills) or cut.tool_id <= 0 or
                not isfinite(cut.depth_m) or cut.depth_m <= 0 or
                not isfinite(cut.feed_m_s) or cut.feed_m_s <= 0):
            raise ValueError("A spindle pass needs a pattern hole, loaded tool, positive depth and feed")
        hole = pattern.drills[cut.hole]
        if cut.operation == "drill":
            if cut.hole in drilled or cut.depth_m < pattern.thickness_m:
                raise ValueError("Drill the hole through the sheet once")
            drilled.add(cut.hole)
        elif cut.operation not in ("tap","bevel") or cut.hole not in drilled:
            raise ValueError("Drill the pilot hole before tapping or beveling")

        pitch = None
        if cut.operation == "tap":
            diameter,pitch = fasteners.spec(cut.thread)
            if hole.diameter_m >= diameter or cut.depth_m < pattern.thickness_m:
                raise ValueError("A through tap needs a pilot smaller than the thread")
        elif cut.thread is not None or (cut.operation == "bevel" and cut.depth_m >= pattern.thickness_m):
            raise ValueError("Only taps take a thread and bevels must leave some full-depth bore")

        x,y = hole.center_m
        tape.move({"x":x-origin[0],"y":y-origin[1]},cut.feed_m_s,acceleration)
        tape.set_tool(mode=fab_kpath.TOOL_SPINDLE,tool_id=cut.tool_id,power=power)
        if pitch is None:
            tape.move({"down":cut.depth_m},cut.feed_m_s,acceleration)
            tape.move({"down":-clearance_m},cut.feed_m_s,acceleration)
        else:
            # Move at the specified axial feed, with one spindle turn per pitch.
            tape.move({"down":0.},cut.feed_m_s,acceleration)
            turns = cut.depth_m/pitch
            axis_scale = hypot(1.,1./pitch)
            tape.move({"down":cut.depth_m,"spindle_turns":turns},
                      cut.feed_m_s*axis_scale,acceleration*axis_scale)
            tape.move({"down":0.,"spindle_turns":0.},
                      cut.feed_m_s*axis_scale,acceleration*axis_scale)
            tape.move({"down":-clearance_m},cut.feed_m_s,acceleration)
        tape.set_tool(mode=fab_kpath.TOOL_OFF,power=0.)
    if passes:
        tape.move({"x":0.,"y":0.},passes[-1].feed_m_s,acceleration)
    tape.event(1)
    return tape.pack()


def _cut_plan(pattern, *, spindle_passes, spindle_clearance_m, **setup):
    passes = tuple(spindle_passes)
    origin = (0.,0.,-spindle_clearance_m,0.)
    phases = []
    setup.setdefault("serial",2)
    if passes:
        spindle = spindle_tape(pattern,passes,clearance_m=spindle_clearance_m,
                               acceleration=setup["acceleration"],power=setup["power"],serial=setup["serial"]+1)
        phases.append(_MotionPhase("spindle",spindle,origin))
    phases.append(_MotionPhase("laser",laser_tape(pattern,**setup),origin))
    seconds = sum(fab_kpath.duration(phase.tape) for phase in phases)
    return CutSheet(pattern,seconds,passes), phases


def plan_flat_panel(pattern, stock, *, speed, acceleration, power, spindle_passes=None):
    """Plan a flat panel against the stock's actual material, gauge and dimensions."""
    if spindle_passes is None:
        bits = {diameter:index+1 for index,diameter in
                enumerate(sorted({hole.diameter_m for hole in pattern.drills}))}
        spindle_passes = tuple(SpindlePass(index,bits[hole.diameter_m],"drill",pattern.thickness_m+.0005,.004)
                               for index,hole in enumerate(pattern.drills))
    passes = tuple(spindle_passes)
    if pattern.bends or any(cut.operation != "drill" for cut in passes):
        raise ValueError("Flat panel pickup supports through-drills and cutouts")
    if {cut.hole for cut in passes} != set(range(len(pattern.drills))):
        raise ValueError("The sheet job needs a through drill pass for every specified hole")
    return _cut_plan(pattern,spindle_passes=passes,spindle_clearance_m=.005,stock_size_m=stock.size_m,
                     stock_material=stock.material,stock_thickness_m=stock.thickness_m,
                     speed=speed,acceleration=acceleration,power=power)


def cut_sheet(pattern, *, spindle_passes=(), spindle_clearance_m=.005, **setup):
    """Run the CNC motion. Drill and finish holes before laser release."""
    blank, phases = _cut_plan(pattern,spindle_passes=spindle_passes,
                              spindle_clearance_m=spindle_clearance_m,**setup)
    controller = _SheetMotionCard("sheet-cutter",4)
    controller.load(phases)
    controller.step(blank.cycle_s)
    return blank


def brake_tape(pattern, *, feed_m_s, accel_m_s2, angular_rad_s, angular_accel_rad_s2, serial=0):
    """Position each developed bend under the brake, clamp, fold and release."""
    limits = (feed_m_s,accel_m_s2,angular_rad_s,angular_accel_rad_s2)
    if not all(isfinite(value) and value > 0. for value in limits):
        raise ValueError("Set positive brake angle and feed limits")
    tape = fab_kpath.Tape(("x","y","yaw","clamp","fold"),(0.,0.,0.,0.,0.),serial=serial)
    for bend in pattern.bends:
        (ax,ay),(bx,by) = bend.line_m
        tape.move({"x":(ax+bx)*.5,"y":(ay+by)*.5},feed_m_s,accel_m_s2)
        tape.move({"yaw":atan2(by-ay,bx-ax)},angular_rad_s,angular_accel_rad_s2)
        tape.move({"clamp":pattern.thickness_m},feed_m_s,accel_m_s2)
        tape.move({"fold":radians(bend.angle_deg)},angular_rad_s,angular_accel_rad_s2)
        tape.move({"fold":0.},angular_rad_s,angular_accel_rad_s2)
        tape.move({"clamp":0.},feed_m_s,accel_m_s2)
    tape.move({"x":0.,"y":0.},feed_m_s,accel_m_s2)
    tape.move({"yaw":0.},angular_rad_s,angular_accel_rad_s2)
    tape.event(1)
    return tape.pack()


def bent_cover(patterns, blank):
    """Form a cut cover into the case's folded section, preserving the cut vents."""
    if blank.pattern != patterns.cover:
        raise ValueError("The cut sheet belongs to a different case")
    cover,*returns = deepcopy(patterns.cover_parts)
    attrs = cover.attributes
    half = attrs["sheet_half_length_m"]
    u, v, axis = (np.asarray(attrs[key]) for key in ("sheet_u","sheet_v","sheet_axis"))
    windows = list(patterns.cover_windows_m)
    flanges = {part.identity: part for part in returns}
    for tab in patterns.cover_returns:
        start,end = tab.a-tab.face.start,tab.b-tab.face.start
        windows.append((tab.face.segment,start-tab.relief,end+tab.relief,-half,-half+tab.setback))
        nx,ny = tab.face.outward
        outward = u*nx+v*ny
        along = -u*ny+v*nx
        a,b = tab.face.a
        part = flanges[tab.identity]
        corner = np.asarray(cover.position) + u*a + v*b + along*((start+end)*.5)
        part.position = tuple(corner+axis*(-half+tab.setback))
        # A quarter arc begins at the tangent on the wrapper and turns into the return leg.
        radius = tab.setback
        path = [(radius*cos(radians(deg)),radius*(1+sin(radians(deg)))) for deg in range(-90,1,15)]
        path[0] = (0.,0.)
        if tab.leg > radius:
            path.append((radius,tab.leg))
        part.attributes.update(shape="folded-sheet",sheet_path_m=path,
                               sheet_axis=along.tolist(),sheet_u=(-axis).tolist(),sheet_v=(-outward).tolist(),
                               sheet_thickness_m=attrs["sheet_thickness_m"],sheet_half_length_m=(end-start)*.5)
        part.half_extent_m = tuple(np.abs(along)*(end-start)*.5 + np.abs(axis)*radius + np.abs(outward)*tab.leg)
    if windows:
        attrs["sheet_windows_m"] = [list(window) for window in windows]
    parts_by_id = {cover.identity:cover, **flanges}
    bevels = {}
    for cut in blank.spindle_passes:
        if cut.operation == "bevel":
            bevels[cut.hole] = max(cut.depth_m,bevels.get(cut.hole,0.))
    for cut in blank.spindle_passes:
        if cut.operation != "drill":
            continue
        bore = patterns.cover_bores[cut.hole]
        drilled = parts_by_id[bore.part].attributes
        segment = bore.segment if bore.segment is not None else len(drilled["sheet_path_m"])-2
        hole = patterns.cover.drills[cut.hole]
        drilled.setdefault("sheet_bores_m",[]).append(
            [segment,bore.along,bore.axial,hole.diameter_m*.5,bevels.get(cut.hole,0.)])
    return (cover,*returns)


def _panel_part(identity, blank):
    from studio_materials import density_kg_m3

    pattern = blank.pattern
    corners = [(x,y,0.) for x,y in pattern.outline_m]
    contours = [[(x,y,0.) for x,y in cut] for cut in pattern.cutouts_m]
    for cut in blank.spindle_passes:
        hole = pattern.drills[cut.hole]
        cx,cy = hole.center_m
        r = hole.diameter_m*.5
        angles = (i*pi/16 for i in range(32))
        contours.append([(cx+r*cos(a),cy+r*sin(a),0.) for a in angles])
    half = tuple(max(abs(point[axis]) for point in corners) for axis in range(2))
    def area(loop):
        x,y,_ = np.asarray(loop).T
        return abs(float(x @ np.roll(y,-1) - y @ np.roll(x,-1)))*.5

    remaining = area(corners)-sum(area(loop) for loop in contours)
    density = density_kg_m3(pattern.material)
    if not isfinite(remaining) or remaining <= 0. or density is None:
        raise ValueError(f"{pattern.part}: panel needs a positive area and known stock density")
    return MachinePart(f"{identity}/{pattern.part}","structural-member",(0.,0.,0.),
                       (*half,pattern.thickness_m*.5),mass_kg=remaining*pattern.thickness_m*density,
                       material=pattern.material,part_role="cut-panel",
                       attributes={"shape":"panel", "panel_corners_m":corners, "panel_holes_m":contours,
                                   "panel_thickness_m":pattern.thickness_m})


def cracked_cover(patterns, blank, failed):
    """Release the broken blank as separate sheet pieces along the failed folds.

    The blank's transverse return tabs extend from the rear edge; its other
    folds run across the body. Work in developed coordinates so the fragments
    retain the original cutouts and drilled holes, including detached tabs.
    """
    from mesh_primitives import _clip_vertical

    pattern = blank.pattern
    outline = list(pattern.outline_m)
    fragments = []
    body_bends = len(pattern.bends) - len(patterns.cover_returns)
    for index in failed:
        if index < body_bends:
            continue
        tab = patterns.cover_returns[index - body_bends]
        line = pattern.bends[index].line_m[0][1]
        outline = [(x, line if x in (tab.a, tab.b) and y == tab.free_edge else y) for x,y in outline]
        fragments.append(_rect(tab.a,line,tab.b,tab.free_edge))
    body = [np.asarray(point) for point in outline]
    boundaries = sorted(pattern.bends[index].line_m[0][0] for index in failed if index < body_bends)
    edges = [-float("inf"),*boundaries,float("inf")]
    for left,right in zip(edges,edges[1:]):
        polygon = _clip_vertical(_clip_vertical(body,left,1),right,-1)
        fragments.append(tuple(tuple(point) for point in polygon))

    pieces = []
    for index,polygon in enumerate(fragments):
        # The developed design keeps its holes and windows clear of each fold.
        cutouts = tuple(cut for cut in pattern.cutouts_m if _inside(cut[0],polygon))
        drills = []
        passes = []
        for cut in blank.spindle_passes:
            if cut.operation != "drill":
                continue
            hole = pattern.drills[cut.hole]
            if _inside(hole.center_m,polygon):
                passes.append(SpindlePass(len(drills),cut.tool_id,cut.operation,cut.depth_m,cut.feed_m_s))
                drills.append(hole)
        fragment = Pattern(f"{pattern.part}.fragment-{index+1}",pattern.material,pattern.thickness_m,
                           polygon,cutouts,tuple(drills))
        piece = _panel_part("cracked",CutSheet(fragment,blank.cycle_s,tuple(passes)))
        piece.part_role = "cracked-sheet"
        piece.attributes["cracked_bends"] = list(failed)
        pieces.append(piece)
    return tuple(pieces)


class _SheetMotionCard:
    """The placed motion PCB, its tape allocations and its step state."""

    def __init__(self, name, axes):
        self.machine = fab_chips.sheet_motion_machine(name,axes)
        self.memory = pcb.memories(self.machine)["jobmem"]
        self.fields = {}
        self.hold = False
        self._handle = None
        self._phases = ()
        self._elapsed = 0.

    @property
    def phase(self):
        return self._phases[0][0] if self._phases else ""

    def load(self, phases):
        if self.phase:
            raise RuntimeError(f"{self.machine.name} already has a job")
        self._handle = self.memory.store(self.fields,{phase.name:phase.tape for phase in phases})
        self.fields["motion.base"] = phases[0].origin
        self.fields["motion.pos"] = phases[0].origin
        self.fields["motion.serial"] = -1
        self._phases = tuple((phase.name,fab_kpath.duration(phase.tape)) for phase in phases)

    def unload(self):
        if self._handle is not None:
            self.memory.free(self._handle)
            self._handle = None
        self._phases = ()
        self._elapsed = 0.
        self.fields["jobmem.handle"] = self.fields["jobmem.used"] = 0

    def step(self, dt):
        while self._phases:
            name, duration = self._phases[0]
            remaining = max(0.,duration-self._elapsed)
            advance = 0. if self.hold else min(dt,remaining)
            self._elapsed += advance
            due = not self.hold and remaining-advance < 1e-9
            tape = self.memory.read(self._handle)[name]
            inputs = {"motion.tape":tape,"motion.period_s":advance+(1e-8 if due else 0.),
                      "motion.hold":int(self.hold),"motion.ack":0}
            pcb.tick(self.machine,self.fields,inputs,{})
            if not due:
                return
            if self.fields["motion.event"] != 1:
                raise RuntimeError(f"{self.machine.name}: {name} did not reach its completion event")
            inputs["motion.ack"] = self.fields["motion.cursor"]+1
            inputs["motion.period_s"] = 0.
            pcb.tick(self.machine,self.fields,inputs,{})
            if self.fields["motion.busy"]:
                raise RuntimeError(f"{self.machine.name}: {name} did not acknowledge completion")
            self._phases = self._phases[1:]
            self._elapsed = 0.
            dt -= advance
        self.unload()


class SheetMetalShop:
    """Physical sheet jobs through the cutter, brake and pickup tray."""

    def __init__(self, identity, stock, sheets):
        self.identity = identity
        self.stock = stock
        self.sheets = dict(sheets)
        self.cutter = _SheetMotionCard("sheet-cutter",4)
        self.brake = _SheetMotionCard("sheet-brake",5)
        self._cutting = None
        self._forming = None
        self._next_piece = 1
        self._cut = {}
        self._ready = {}
        self._collected = {}

    def start_cut(self, patterns, stock_key, *, spindle_passes, speed, acceleration, power):
        """Load one stock sheet and submit its drill and laser tapes to the cutter card."""
        patterns = deepcopy(patterns)
        return self._start_cut(patterns.cover,patterns,stock_key,spindle_passes,speed,acceleration,power)

    def start_panel(self, pattern, stock_key, *, spindle_passes, speed, acceleration, power):
        """Run a flat panel through the same cutter and release it to pickup when cut."""
        return self._start_cut(deepcopy(pattern),None,stock_key,spindle_passes,speed,acceleration,power)

    def _available_sheet(self, stock_key):
        if self._cutting:
            raise RuntimeError("The sheet cutter already has a job")
        size = self.sheets[stock_key]
        if self.stock.items[stock_key].count < 1:
            raise ValueError(f"No {stock_key} sheets in the cutter's stock")
        return size

    def start_order_panel(self, order, face, stock_key):
        """Load the selected Fabricator drive order into the existing cutter's job memory."""
        from sheet_metal_parts import read_panel_order

        stock = self._available_sheet(stock_key)
        _,(cut,) = read_panel_order(order,faces=(face,))
        _stock_origin(cut.workpiece.blank.pattern,stock)
        return self._load_cut(cut.workpiece.blank,cut.phases,None,stock_key,
                              fabrication_key=cut.workpiece.fabrication_key)

    def _start_cut(self, pattern, cover_patterns, stock_key, spindle_passes, speed, acceleration, power):
        size = self._available_sheet(stock_key)
        passes = tuple(spindle_passes)
        if cover_patterns is None:
            blank, phases = plan_flat_panel(pattern,size,spindle_passes=passes,
                                            speed=speed,acceleration=acceleration,power=power)
        else:
            if {cut.hole for cut in passes if cut.operation == "drill"} != set(range(len(pattern.drills))):
                raise ValueError("The sheet job needs a through drill pass for every specified hole")
            blank, phases = _cut_plan(pattern,spindle_passes=passes,spindle_clearance_m=.005,
                                      stock_size_m=size.size_m,stock_material=size.material,
                                      stock_thickness_m=size.thickness_m,speed=speed,
                                      acceleration=acceleration,power=power)
        return self._load_cut(blank,phases,cover_patterns,stock_key)

    def _load_cut(self, blank, phases, cover_patterns, stock_key, *, fabrication_key=""):
        kind = "cover" if cover_patterns is not None else "panel"
        identity = f"{self.identity}/{kind}/{self._next_piece}"
        work = cover_patterns if cover_patterns is not None else CutPanel(
            identity,stock_key,blank,(_panel_part(identity,blank),),fabrication_key)
        self.cutter.load(phases)
        if not self.stock.take(stock_key):
            self.cutter.unload()
            raise RuntimeError(f"The cutter could not withdraw stock {stock_key}")
        self._next_piece += 1
        self._cutting = identity,stock_key,work,blank
        return identity

    def start_form(self, identity, *, feed_m_s, accel_m_s2, angular_rad_s, angular_accel_rad_s2):
        """Load the selected cut blank on the brake and submit its fold tape."""
        if self._forming:
            raise RuntimeError("The sheet brake already has a job")
        _,_,blank = self._cut[identity]
        tape = brake_tape(blank.pattern,feed_m_s=feed_m_s,accel_m_s2=accel_m_s2,
                          angular_rad_s=angular_rad_s,angular_accel_rad_s2=angular_accel_rad_s2)
        self.brake.load([_MotionPhase("fold",tape,(0.,0.,0.,0.,0.))])
        self._forming = identity,fab_kpath.duration(tape)

    def _step_cutter(self, dt):
        if self._cutting is None:
            return
        self.cutter.step(dt)
        if not self.cutter.phase:
            identity,key,work,blank = self._cutting
            if isinstance(work,CutPanel):
                self._ready[identity] = work
            else:
                self._cut[identity] = key,work,blank
            self._cutting = None

    def _step_brake(self, dt):
        if self._forming is None:
            return
        self.brake.step(dt)
        if self.brake.phase:
            return
        identity,seconds = self._forming
        key,patterns,blank = self._cut[identity]
        from material_physics import bend_crack_probability

        rng = Random(identity)
        failed = tuple(index for index,bend in enumerate(blank.pattern.bends)
                       if rng.random() < bend_crack_probability(blank.pattern.material,
                                                               blank.pattern.thickness_m,bend.inside_radius_m))
        parts = cracked_cover(patterns,blank,failed) if failed else bent_cover(patterns,blank)
        for part in parts:
            part.identity = f"{identity}/{part.identity}"
        self._ready[identity] = FormedCover(identity,key,blank,seconds,parts,failed)
        del self._cut[identity]
        self._forming = None

    def step(self, dt):
        """Advance both machines by the game clock's elapsed time."""
        if not isfinite(dt) or dt < 0.:
            raise ValueError("The shop clock requires nonnegative finite elapsed time")
        self._step_cutter(dt)
        self._step_brake(dt)

    def cut_cover(self, patterns, stock_key, **setup):
        """Run a complete cutter job for offline fabrication."""
        if self.cutter.hold:
            raise RuntimeError("The sheet cutter is on hold")
        identity = self.start_cut(patterns,stock_key,**setup)
        self._step_cutter(self._cutting[-1].cycle_s)
        return identity

    def form_cover(self, identity, **setup):
        """Run a complete brake job for offline fabrication."""
        if self.brake.hold:
            raise RuntimeError("The sheet brake is on hold")
        self.start_form(identity,**setup)
        self._step_brake(self._forming[1])
        return self.workpiece(identity)

    def pick_up(self, identity, inventory):
        """Move the actual workpiece to Living Map inventory, with its mesh identity."""
        from src.compiler.abstract_ui_tools import InventoryItem

        piece = self._ready[identity]
        properties = [("material",piece.blank.pattern.material)]
        label = piece.blank.pattern.part
        if isinstance(piece,FormedCover) and piece.cracked_bends:
            label = f"{label} (cracked)"
            properties.append(("defect","cracked-bends:" + ",".join(str(i+1) for i in piece.cracked_bends)))
        if isinstance(piece,CutPanel) and piece.fabrication_key:
            properties.append(("fabrication_key",piece.fabrication_key))
        carried = inventory.add(InventoryItem(f"held:{identity}",piece.identity,label,
                                              properties=tuple(properties)))
        self._collected[identity] = piece
        del self._ready[identity]
        return carried

    def workpiece(self, identity):
        """Resolve the same mesh in either tray or player custody."""
        return self._ready[identity] if identity in self._ready else self._collected[identity]
