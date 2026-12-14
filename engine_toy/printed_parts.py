"""The bench printer's part profiles, preview meshes and prepared Kpath jobs."""

from dataclasses import dataclass
from hashlib import sha256
import json
from math import acos, ceil, cos, hypot, pi, sin

import fab_chips as chips
import fab_kpath as kp
from lab_instrument import KNOB_HEIGHT, KNOB_RADIUS
from machines import MachinePart
from panel_controls import D_FLAT, POTS, DEFAULT_POT, SHAFT_BASE

KNOB_SHAFT_DIAMETER, KNOB_SHAFT_KIND, *_ = POTS[DEFAULT_POT]
KNOB_SEAT_M = SHAFT_BASE+.0001


def _circle(x, z, radius, count=32):
    return tuple((x+radius*cos(angle),z+radius*sin(angle))
                 for angle in (2*pi*i/count for i in range(count)))


def _knob_bore(count=32):
    clearance = .0001
    radius = KNOB_SHAFT_DIAMETER*.5 + clearance
    angle = acos((D_FLAT+clearance)/radius)
    return tuple((radius*cos(a),radius*sin(a))
                 for a in (angle+(2*pi-2*angle)*i/count for i in range(count+1)))


@dataclass(frozen=True)
class PrintedPart:
    key: str
    label: str
    height: float
    outline: tuple
    holes: tuple

    @property
    def revision(self):
        geometry = json.dumps((self.key,self.height,self.outline,self.holes),separators=(",",":"))
        return sha256(geometry.encode()).hexdigest()

    def mesh(self, identity, center, **attributes):
        """Build the tray mesh from the same contours that the printer fills."""
        def planar(ring):
            return [(x,0.,z) for x,z in ring]

        hx,hz = (max(abs(point[axis]) for point in self.outline) for axis in (0,1))
        return MachinePart(identity,"structural-member",center,(hx,self.height*.5,hz),
                           material="polypropylene-black",part_role="printed-workpiece",
                           attributes={"shape":"panel","panel_corners_m":planar(self.outline),
                                       "keyed_u":[1.,0.,0.],"keyed_axis":[0.,1.,0.],
                                       "panel_holes_m":[planar(ring) for ring in self.holes],
                                       "panel_thickness_m":self.height,"print_revision":self.revision,**attributes})

    def prepare(self):
        """Fill each layer with extrusion strokes clipped to the profile and bores."""
        bead = .00048
        layers = ceil(self.height/.0004)
        rise = self.height/layers
        zmin,zmax = (bound(p[1] for p in self.outline) for bound in (min,max))
        lines = ceil((zmax-zmin)/bead)
        spacing = (zmax-zmin)/lines
        rings = (self.outline,*self.holes)
        strokes = []
        for row in range(lines):
            z = zmin+(row+.5)*spacing
            cuts = sorted(x+(z-a)*(u-x)/(b-a) for ring in rings
                          for (x,a),(u,b) in zip(ring,(*ring[1:],ring[0]),strict=True)
                          if a <= z < b or b <= z < a)
            for left,right in zip(cuts[::2],cuts[1::2],strict=True):
                if right-left > bead:
                    strokes.append(((left+bead*.5,z),(right-bead*.5,z)))
        tape = kp.Tape(("x","z","lift"),(0.,0.,0.))
        volume = 0.
        for layer in range(layers):
            tape.move({"lift":(layer+1)*rise},.04,.45)
            paths = strokes if layer%2 == 0 else ((b,a) for a,b in reversed(strokes))
            for (x,z),(u,v) in paths:
                tape.move({"x":x,"z":z},.075,.65)
                tape.set_tool(mode=chips.PRINT_EXTRUDE,power=.72)
                tape.move({"x":u,"z":v},.055,.55)
                tape.set_tool(mode=kp.TOOL_OFF,power=0.)
                volume += hypot(u-x,v-z)*bead*rise
        tape.move({"lift":self.height+.002},.04,.45)
        tape.move({"x":0.,"z":0.},.075,.65)
        tape.event(chips.PRINT_FINISHED)
        return tape.pack(),ceil(1e9*volume)


PARTS = {
    "knob": PrintedPart("knob","Printed D-shaft knob",KNOB_HEIGHT,
                        _circle(0.,0.,KNOB_RADIUS),(_knob_bore(),)),
    "bracket": PrintedPart("bracket","Printed corner bracket",.005,
                           ((-.018,-.012),(.018,-.012),(.018,-.003),(-.005,.012),(-.018,.012)),
                           (_circle(-.011,.005,.0017),_circle(.011,-.007,.0017))),
}
