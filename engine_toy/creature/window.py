"""A native window where every creature stands, live, to be shoved. No browser: pygame opens it, OpenGL draws it, and the motion is the
compiled step (`live`) with the compiled settling law (`resonance`) on every core.

    pip install pygame moderngl        # and Turing's own requirements, with clang on the path
    python -m creature.window          # in engine_toy; the first start compiles, later ones do not

    drag from a creature   shove it that way, harder the longer the drag       1 2 3 4 animals, relatives, House guests, mechs
    click it               shove it away from you at the strength shown5 6     insects, all of them
    [ ]                    strength: m/s for a weight 1 m up, less for less    T       every muscle's own tremor: normal, tired, severe, off
    right drag, wheel      look around, come closer                            V       settle vibration, on or off
    R, space, Esc          stand them up, pause, leave                         F       the force each node needs, drawn
                                                                               C       swing what is free as a counterweight
                                                                               Z       let tension fade while the ears are quiet
                                                                               B       brace the core and crouch a little at any trouble
                                                                               G       take a step when the weight is falling
                                                                               I       let the resting pose go while the ears feel trouble
                                                                               N       let the network drive, for the creatures that have one
                                                                               E P O   show what the eyes see, what hurts, a robot's power cord
"""
from __future__ import annotations

import argparse
import math
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from . import anybody, aware, live, nerves, resonance, toys, yoke

STOCK = Path(__file__).with_name("stock")
NINE = "person dog cat horse hen elephant frog lizard theropod".split()
ALL = 6                                                          # the key after the last group's shows them together
LEVELS = "off", "normal", "tired", "severe"                       # what T goes through

BODY_V = """#version 330
in vec3 at; in vec3 normal; in vec3 ink; in vec4 bones; in vec4 shares;
uniform vec4 rig[120]; uniform mat4 view; uniform vec3 stand; uniform float flat_;
out vec3 n_; out vec3 w_; out vec3 ink_;
void main() {
    vec3 p = vec3(0.), n = vec3(0.);
    for (int k = 0; k < 4; k++) {
        int i = 3*int(bones[k]+.5); vec4 x = rig[i], y = rig[i+1], z = rig[i+2];
        p += shares[k]*vec3(dot(x, vec4(at, 1.)), dot(y, vec4(at, 1.)), dot(z, vec4(at, 1.)));
        n += shares[k]*vec3(dot(x.xyz, normal), dot(y.xyz, normal), dot(z.xyz, normal));
    }
    if (flat_ > 0.) { p.x += .35*p.y; p.z -= .22*p.y; p.y = .002; }
    p += stand; n_ = n; w_ = p; ink_ = ink; gl_Position = view*vec4(p, 1.);
}"""
BODY_F = """#version 330
in vec3 n_; in vec3 w_; in vec3 ink_; uniform vec3 eye; uniform float flat_; out vec4 colour;
void main() {
    if (flat_ > 0.) { colour = vec4(.05, .10, .10, 1.); return; }
    vec3 n = normalize(n_), v = normalize(eye-w_);
    float l = max(dot(n, normalize(vec3(-.35, .85, .45))), 0.), b = .5+.5*n.y, r = pow(1.-max(dot(n, v), 0.), 3.);
    colour = vec4(ink_*(vec3(.30, .36, .38)*b+.14+vec3(.80, .74, .64)*l)+r*vec3(.30, .42, .40)*b, 1.);
}"""
LINE_V = "#version 330\nin vec3 at; in vec3 ink; uniform mat4 view; out vec3 ink_; void main() { ink_ = ink; gl_Position = view*vec4(at, 1.); }"
LINE_F = "#version 330\nin vec3 ink_; out vec4 colour; void main() { colour = vec4(ink_, 1.); }"
TEXT_V = "#version 330\nin vec2 at; in vec2 uv; out vec2 uv_; void main() { uv_ = uv; gl_Position = vec4(at, 0., 1.); }"
TEXT_F = "#version 330\nin vec2 uv_; uniform sampler2D page; out vec4 colour; void main() { colour = texture(page, uv_); }"


def stock():
    """(name, group, file) of every creature that comes with the window."""
    animals = sorted((STOCK/"animals").glob("*.glb"), key=lambda f: (NINE.index(f.stem) if f.stem in NINE else 99, f.stem))
    house = [STOCK/"house"/f"{kind}.glb" for kind in toys.KIN]
    machines, insects = (sorted((STOCK/kind).glob("*.glb")) for kind in ("machines", "insects"))
    return ([(f.stem.replace("-", " ").capitalize(), 0 if f.stem in NINE else 1, f) for f in animals]
            + [("House "+("person" if f.stem == "member" else f.stem.replace("-", " ")), 2, f) for f in house]
            + [(f.stem.capitalize()+" (mech)", 3, f) for f in machines]
            + [("Praying mantis" if f.stem == "mantis" else f.stem.capitalize(), 4, f) for f in insects]
            + [(f.stem.replace("-", " ").capitalize(), 5, f) for f in sorted((STOCK/"stable").glob("*.glb"))])


class Standing:
    """One creature on the floor: its live motion, and what is needed to draw it."""

    def __init__(self, name, group, motion):
        self.name, self.group, self.live = name, group, motion
        self.owed, self.spot = 0., np.zeros(3)
        self.slow, self.pace = max(1., 1/240/motion.dt), motion.tall**.5
        rig = motion.body.rig
        self.rest = np.array([b[2] for b in rig.bones], float)
        prims = [p for m in rig.meshes for p in m.primitives]
        ink = lambda p: np.array(rig.materials[p.material]["pbrMetallicRoughness"].get("baseColorFactor", (.7, .7, .7, 1.))[:3], float)**(1/2.2)
        self.vertices = np.concatenate([np.c_[p.positions, p.normals, np.tile(ink(p), (len(p.positions), 1)), p.joints, p.weights] for p in prims]).astype("f4")
        first = np.cumsum([0]+[len(p.positions) for p in prims])
        self.faces = np.concatenate([p.faces+k for p, k in zip(prims, first)]).astype("i4")
        low, high = self.vertices[:, :3].min(0), self.vertices[:, :3].max(0)
        self.high, self.wide = float(high[1]), float(max(high[0]-low[0], high[2]-low[2]))
        self.size = 1.5/max(self.high, .85*self.wide)            # drawn about as big as each other
        self.high, self.wide = self.size*self.high, self.size*self.wide

    def advance(self, seconds):
        """`seconds` of the window's time, as far as whole ticks go. Returns the ticks made.

        A small body is quick: a ladybug's fall is over in a fortieth of a second. So whatever stands lower than a metre is
        shown slowed (`slow` times), at 240 ticks a second; what stands higher moves as slowly as it really does.
        """
        self.owed += seconds/self.slow/self.live.dt
        many = int(self.owed)
        self.owed -= many
        for _ in range(many):
            self.live.tick()
        return many

    def rig(self):
        """Every bone's rows, as the shader takes them."""
        turns, places = self.live.pose()
        return self.size*np.concatenate([turns, (places-np.einsum("bij,bj->bi", turns, self.rest))[:, :, None]], 2).astype("f4")

    def at(self, place):
        """Where a place on it is in the room."""
        return self.size*np.asarray(place)+self.spot

    @property
    def fallen(self):
        return self.live.spans["turn"][4] < .7

    def needs(self):
        """(node places, the force each would take to be still, in newtons)."""
        calm, coms = self.live.calm, self.live.spans["coms"].reshape(-1, 3)
        k = {n: np.asarray(v).view(resonance._Plain) for n, v in calm.k.items()}
        thrown = np.asarray(resonance._carried(k, "now", "before", k["hist"], 1.)[2])[0, :12*len(coms)].reshape(3, -1).T
        force = -thrown*calm.k["rate"][0, 0]**2*calm.k["mass"]*(calm.seen > len(calm.hist))
        return coms, force.reshape(len(coms), 4, 3).sum(1)


def look(eye, at, up=(0., 1., 0.)):
    z = np.subtract(eye, at); z = z/np.linalg.norm(z)
    x = np.cross(up, z); x = x/np.linalg.norm(x)
    m = np.eye(4)
    m[:3, :3] = x, np.cross(z, x), z
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def lens(angle, aspect, near=.05, far=200.):
    f = 1/math.tan(angle/2)
    return np.array([[f/aspect, 0, 0, 0], [0, f, 0, 0], [0, 0, (far+near)/(near-far), 2*far*near/(near-far)], [0, 0, -1, 0]])


class Window:
    def __init__(self, size=(1280, 760), workers=None):
        import moderngl
        import pygame
        self.pg, self.gl = pygame, moderngl
        pygame.display.init(); pygame.font.init()
        for name, value in (("CONTEXT_MAJOR_VERSION", 3), ("CONTEXT_MINOR_VERSION", 3), ("CONTEXT_PROFILE_MASK", pygame.GL_CONTEXT_PROFILE_CORE), ("MULTISAMPLEBUFFERS", 1), ("MULTISAMPLESAMPLES", 4)):
            pygame.display.gl_set_attribute(getattr(pygame, "GL_"+name), value)
        try:
            pygame.display.set_mode(size, pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE)
        except pygame.error:                                     # a display with no smooth edges to give
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 0)
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 0)
            pygame.display.set_mode(size, pygame.OPENGL | pygame.DOUBLEBUF | pygame.RESIZABLE)
        pygame.display.set_caption("Creatures")
        self.c = moderngl.create_context()
        self.body, self.line, self.text = (self.c.program(vertex_shader=v, fragment_shader=f) for v, f in ((BODY_V, BODY_F), (LINE_V, LINE_F), (TEXT_V, TEXT_F)))
        self.font, self.small = pygame.font.Font(None, 28), pygame.font.Font(None, 22)
        self.page = None
        self.quad = self.c.vertex_array(self.text, [(self.c.buffer(np.array([-1, -1, 0, 1, 1, -1, 1, 1, -1, 1, 0, 0, 1, 1, 1, 0], "f4").tobytes()), "2f 2f", "at", "uv")])
        self.workers = workers or os.cpu_count() or 2
        self.pool = ThreadPoolExecutor(self.workers)
        self.cast, self.group, self.strength = [], 0, .4
        self.lets, self.sees, self.hurts, self.cord, self.yoke = False, False, False, False, False
        self.minds = False
        self.steps, self.ease, self.brace, self.settle, self.swing, self.tremor, self.forces, self.paused = False, False, False, True, True, "off", False, False
        self.yaw, self.pitch, self.near, self.pace, self.held = .3, .26, 1., 1., None
        self.say("Compiling the creatures. The first start takes a few minutes.")

    # -------------------------------------------------------------- who is here
    def fill(self, only=None):
        chosen = [x for x in stock() if only is None or x[2].stem in only]
        bodies = []
        for name, group, file in chosen:
            self.say(f"Weighing {name}")
            bodies.append(toys.load(file) if group == 2 else anybody.load(file))
        self.say("Compiling the creatures. The first start takes a few minutes.")
        self.herd = live.Herd(bodies)
        self.cast = [Standing(name, group, motion) for (name, group, _), motion in zip(chosen, self.herd)]
        for x, (_, group, file) in zip(self.cast, chosen):
            x.weights = nerves.known(("house-" if group == 2 else "")+file.stem)
            x.lines = self.c.buffer(x.vertices.tobytes())
            x.drawn = self.c.vertex_array(self.body, [(x.lines, "3f 3f 3f 4f 4f", "at", "normal", "ink", "bones", "shares")], self.c.buffer(x.faces.tobytes()))
        self.show(min(x.group for x in self.cast))

    def show(self, group):
        self.group = group
        here = self.here = [x for x in self.cast if group == ALL or x.group == group]
        if not here:
            return
        lines, room = [[]], 1. if len(here) < 4 else 1.7/math.sqrt(len(here))          # rows of about equal length, each creature given its own width
        whole = sum(x.wide+.35 for x in here)
        for x in here:
            if sum(y.wide+.35 for y in lines[-1]) > room*whole:
                lines.append([])
            lines[-1].append(x)
        back, self.span = 0., 0.
        for line in lines:
            wide, left = sum(x.wide+.35 for x in line), 0.
            for x in line:
                x.spot = np.array([left+.5*(x.wide+.35)-.5*wide, 0., -back])
                left += x.wide+.35
            back += max(x.wide for x in line)*.8+.7
            self.span = max(self.span, wide)
        deep = back-max(x.wide for x in lines[-1])*.8-.7
        high = max(x.high for x in here)
        self.span = max(self.span+.4*deep, 1.6*high)
        self.middle = np.array([0., .45*high, -.5*deep])

    def stand(self):
        self.herd[:] = [live.Live(self.herd, x.live.body) for x in self.cast]
        for x, motion in zip(self.cast, self.herd):
            x.live, x.owed = motion, 0.

    # -------------------------------------------------------------- time
    def advance(self, seconds):
        """Every creature on show, this much further, on all the cores."""
        for x in self.here:
            if self.minds and x.live.mind is None and x.weights is not None:
                x.live.mind = nerves.Mind(x.live, x.weights)
            elif not self.minds:
                x.live.mind = None
            x.live.calm.on, x.live.swing.on, x.live.ease.strength = self.settle, self.swing, .6*self.ease
            x.live.stepping.strength = 1.*self.steps
            x.live.spans["adrift"][0] = aware.LETS*self.lets
            x.live.cord = self.cord
            x.live.spans["yoke"][0] = float(self.yoke)
            x.live.ease.core, x.live.crouch.strength = 1.*self.brace, 1.*self.brace
            if x.live.tremor.level != self.tremor:
                x.live.tremor.level, x.live.shaking = self.tremor, 0.
        return sum(self.pool.map(lambda x: x.advance(seconds)*x.live.dt*x.slow, self.here))/len(self.here)

    # -------------------------------------------------------------- pictures
    def camera(self):
        w, h = self.pg.display.get_window_size()
        aspect = w/max(h, 1)
        far = self.near*(.46*self.span/aspect/math.tan(.35)+.12*self.span)
        way = np.array([math.sin(self.yaw)*math.cos(self.pitch), math.sin(self.pitch), math.cos(self.yaw)*math.cos(self.pitch)])
        self.eye = self.middle+far*way
        self.view = lens(.7, aspect) @ look(self.eye, self.middle)
        return w, h

    def seen(self, at):
        """Where a place in the room is in the window, in pixels."""
        w, h = self.pg.display.get_window_size()
        x, y, _, d = self.view @ np.append(at, 1.)
        return (.5+.5*x/d)*w, (.5-.5*y/d)*h

    def draw(self):
        w, h = self.camera()
        c, view = self.c, self.view.T.astype("f4").tobytes()
        c.viewport = 0, 0, *self.pg.display.get_window_size()
        c.clear(.055, .13, .14)
        c.enable(self.gl.DEPTH_TEST)
        reach = 2.2*self.span
        rows = [((x, 0, -reach), (x, 0, reach)) for x in np.arange(-math.ceil(reach), math.ceil(reach)+1)]+[((-reach, 0, z), (reach, 0, z)) for z in np.arange(-math.ceil(reach), math.ceil(reach)+1)]
        self.strokes([(a, b, (.10, .21, .22)) for a, b in rows], view)
        self.body["view"].write(view)
        self.body["eye"].value = tuple(self.eye)
        for flat in (1., 0.):
            self.body["flat_"].value = flat
            for x in self.here:
                rig = np.zeros((120, 4), "f4")
                mine = x.rig().reshape(-1, 4)
                rig[:len(mine)] = mine
                self.body["rig"].write(rig.tobytes())
                self.body["stand"].value = tuple(x.spot)
                x.drawn.render()
        self.words(w, h)

    def hips(self, x):
        return x.at(x.live.spans["hips"])

    def strokes(self, strokes, view):
        data = np.array([[*p, *ink] for a, b, ink in strokes for p in (a, b)], "f4")
        self.line["view"].write(view)
        lines = self.c.buffer(data.tobytes())
        array = self.c.vertex_array(self.line, [(lines, "3f 3f", "at", "ink")])
        array.render(self.gl.LINES)
        array.release(); lines.release()

    def words(self, w, h):
        page = self.pg.Surface((w, h), self.pg.SRCALPHA)
        for x in self.here:
            if len(self.here) < 20:
                px, py = self.seen(x.spot+[0., -.07*self.span/3, .35])
                label = self.small.render(x.name+(f", slowed {x.slow:.0f}x" if x.slow > 1.5 else "")+(" (down)" if x.fallen else ""), True, (255, 190, 120) if x.fallen else (205, 225, 220))
                page.blit(label, (px-label.get_width()/2, py))
        if self.forces:                                          # as long as the square root of the force: a tremor and a shove both show
            for x in self.here:
                for p, f in zip(*x.needs()):
                    f = f/x.live.spans["step"][3]                # as a share of its weight, so a ladybug's shows beside a horse's
                    size = np.linalg.norm(f)
                    if size > .05:
                        self.arrow(page, x.at(p), x.at(p)+.1*f/math.sqrt(size), (255, 160, 70), 2)
        few = len(self.here) < 20
        for x in self.here:
            s = x.live.spans
            being, weight = x.at(s["being"][:3]), x.at(s["sense"][[15, 18, 16]])
            if self.sees and few:                                # each ray, as bright as what it says
                for r, v in enumerate(s["seen"]):
                    a, b = self.seen(x.at(s["eye_from"][3*(r//aware.RAYS)+np.arange(3)])), self.seen(x.at(s["eye_to"][3*r:3*r+3]))
                    self.pg.draw.line(page, (int(60+195*v), int(60+180*v), int(80+80*v)), a, b, 1)
            if self.cord:
                self.pg.draw.lines(page, (16, 16, 18), False, [self.seen(x.at(p)) for p in s["cord_at"].reshape(-1, 3)], 3)
            # what it is (its weight) and where it holds itself from (its being), and the lever between
            a, b, reach = self.seen(being), self.seen(weight), .2*x.high
            self.pg.draw.line(page, (240, 240, 235), a, b, 2)
            if s["tip"][0] > .02:                                       # a ring that fills as it nears tipping over
                self.pg.draw.arc(page, (255, 209, 102) if s["tip"][0] < .5 else (255, 106, 61), (b[0]-14, b[1]-14, 28, 28), math.pi/2, math.pi/2+2*math.pi*s["tip"][0], 4)
            self.pg.draw.line(page, (90, 220, 230), a, self.seen(being+[0., reach, 0.]), 2)          # upright, as it means to be
            self.pg.draw.line(page, (240, 120, 200), a, self.seen(being+reach*s["being"][3:]), 3)     # as it is
            self.pg.draw.polygon(page, (90, 220, 230), [(a[0], a[1]-7), (a[0]+7, a[1]), (a[0], a[1]+7), (a[0]-7, a[1])])
            self.pg.draw.circle(page, (255, 255, 255), b, 6)
            self.pg.draw.circle(page, (35, 17, 10), b, 6, 2)
            if self.yoke:
                left, right = [self.seen(x.at(p)) for p in x.live.spans["yoke_at"].reshape(4, 3)[:2]]
                self.pg.draw.line(page, (190, 140, 80), left, right, 4)
                for end, pail, water in zip((left, right), self.pails(x), x.live.spans["yoke"][1:3]):
                    self.pg.draw.line(page, (190, 170, 140), end, pail, 1)
                    self.pg.draw.rect(page, (120, 130, 135), (pail[0]-9, pail[1]-9, 18, 18), 2)
                    self.pg.draw.rect(page, (90, 170, 255), (pail[0]-7, pail[1]+7-14*water, 14, 14*water))
            if self.hurts and few:
                px, py = self.seen(x.spot+[0., x.high, 0.])
                for i, (kind, sharp, whole) in enumerate(zip(aware.KINDS, x.live.pain.now.max(0), x.live.pain.damage.sum(0))):
                    label = self.small.render(f"{kind} {sharp:.1f}, in all {whole:.1f}", True, (255, 150, 130) if sharp > (.9 if i == 2 else .5) else (205, 225, 220))
                    page.blit(label, (px-60, py-90+18*i))
        if self.held and self.held[1] is not None:
            top = self.hips(self.held[0])
            self.arrow(page, top, top+self.held[1], (255, 220, 110), 5)
        on = lambda flag: "on" if flag else "off"
        top = [f"Network drives {on(self.minds)} (N)    Settling vibration {on(self.settle)} (V)    Counterweights {on(self.swing)} (C)    Tranquilizer {on(self.ease)} (Z)    Bracing {on(self.brace)} (B)    Stepping {on(self.steps)} (G)    Pose indifference {on(self.lets)} (I)    Tremor {self.tremor} (T)    Forces {on(self.forces)} (F)    Yoke {on(self.yoke)} (Y)    Shove {self.strength:.1f}  [ ]",
               "Drag from a creature to shove it. Click a bucket to pour water in, right click to empty it. R stands them up. 1 animals, 2 relatives, 3 House, 4 mechs, 5 insects, 6 all."]
        for i, words in enumerate(top):
            page.blit(self.small.render(words, True, (205, 225, 220)), (16, 14+22*i))
        pace = "paused" if self.paused else f"{100*self.pace:.0f}% of real time"
        label = self.small.render(pace, True, (205, 225, 220) if self.pace > .95 or self.paused else (255, 190, 120))
        page.blit(label, (w-label.get_width()-16, h-30))
        self.over(page)

    def arrow(self, page, a, b, ink, thick):
        a, b = np.array(self.seen(a)), np.array(self.seen(b))
        size = np.linalg.norm(b-a)
        if size < 3:
            return
        ahead = (b-a)/size*min(4.*thick, .5*size)
        aside = .5*np.array([-ahead[1], ahead[0]])
        self.pg.draw.line(page, ink, a, b-.5*ahead, thick)
        self.pg.draw.polygon(page, ink, [b, b-ahead+aside, b-ahead-aside])

    def over(self, page):
        size = page.get_size()
        if self.page is None or self.page.size != size:
            if self.page:
                self.page.release()
            self.page = self.c.texture(size, 4)
        self.page.write(self.pg.image.tobytes(page, "RGBA"))
        self.page.use()
        self.c.disable(self.gl.DEPTH_TEST)
        self.c.enable(self.gl.BLEND)
        self.quad.render(self.gl.TRIANGLE_STRIP)
        self.c.disable(self.gl.BLEND)

    def say(self, words):
        """One line on an empty window, while there is nothing else to see."""
        self.pg.event.pump()
        w, h = self.pg.display.get_window_size()
        page = self.pg.Surface((w, h), self.pg.SRCALPHA)
        label = self.font.render(words, True, (205, 225, 220))
        page.blit(label, ((w-label.get_width())/2, h/2))
        self.c.clear(.055, .13, .14)
        self.over(page)
        self.pg.display.flip()

    # -------------------------------------------------------------- hands
    def under(self, at):
        """The creature under the pointer."""
        best = None
        for x in self.here:
            px, py = self.seen(self.hips(x))
            _, top = self.seen(x.spot+[0., x.high, 0.])
            _, foot = self.seen(x.spot)
            reach = .7*max(abs(foot-top), 40)
            off = math.hypot(at[0]-px, at[1]-py)
            if off < reach and (best is None or off < best[0]):
                best = off, x
        return best and best[1]

    def pails(self, x):
        """Where its two buckets are in the window."""
        return [self.seen(x.at(p)) for p in x.live.spans["yoke_at"].reshape(4, 3)[2:]]

    def pail(self, at):
        """(creature, 1 or 2) for the bucket under the pointer, or None."""
        near = [(math.dist(at, p), i, k+1) for i, x in enumerate(self.here) for k, p in enumerate(self.pails(x))] if self.yoke else []
        best = min(near, default=(99., 0, 0))
        return (self.here[best[1]], best[2]) if best[0] < 26 else None

    def way(self, start, now):
        """A drag across the window as a shove along the floor: a third of the window is a hard one."""
        across, up = now[0]-start[0], start[1]-now[1]
        right, ahead = np.array([math.cos(self.yaw), 0., -math.sin(self.yaw)]), np.array([-math.sin(self.yaw), 0., -math.cos(self.yaw)])
        push = (across*right+up*ahead)/(.33*self.pg.display.get_window_size()[1])
        size = np.linalg.norm(push)
        return push*min(1., 1.2/max(size, 1e-9))

    def handle(self, e):
        pg = self.pg
        if e.type == pg.QUIT or e.type == pg.KEYDOWN and e.key == pg.K_ESCAPE:
            return False
        if e.type == pg.KEYDOWN:
            if e.key in (pg.K_1, pg.K_2, pg.K_3, pg.K_4, pg.K_5, pg.K_6, pg.K_7) and (e.key == pg.K_7 or any(x.group == e.key-pg.K_1 for x in self.cast)):
                self.show(e.key-pg.K_1)
            for key, name in ((pg.K_n, "minds"), (pg.K_v, "settle"), (pg.K_c, "swing"), (pg.K_z, "ease"), (pg.K_b, "brace"), (pg.K_g, "steps"), (pg.K_i, "lets"), (pg.K_e, "sees"), (pg.K_p, "hurts"), (pg.K_o, "cord"), (pg.K_y, "yoke"), (pg.K_f, "forces"), (pg.K_SPACE, "paused")):
                if e.key == key:
                    setattr(self, name, not getattr(self, name))
            if e.key == pg.K_t:
                self.tremor = LEVELS[(LEVELS.index(self.tremor)+1) % len(LEVELS)]
            if e.key == pg.K_r:
                self.stand()
            if e.key in (pg.K_LEFTBRACKET, pg.K_RIGHTBRACKET):
                self.strength = min(1.2, max(.1, self.strength+(.1 if e.key == pg.K_RIGHTBRACKET else -.1)))
        elif e.type == pg.MOUSEBUTTONDOWN and e.button in (1, 3) and (pail := self.pail(e.pos)):
            x, side = pail
            water = x.live.spans["yoke"]
            water[side] = min(1., water[side]+yoke.POURS) if e.button == 1 else 0.
        elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
            x = self.under(e.pos)
            self.held = (x, None, e.pos) if x else None
        elif e.type == pg.MOUSEMOTION:
            if self.held:
                far = math.dist(e.pos, self.held[2]) > 8
                self.held = self.held[0], self.way(self.held[2], e.pos) if far else None, self.held[2]
            elif e.buttons[2]:
                self.yaw -= .006*e.rel[0]
                self.pitch = min(1.4, max(.03, self.pitch+.006*e.rel[1]))
        elif e.type == pg.MOUSEBUTTONUP and e.button == 1 and self.held:
            x, way, _ = self.held
            if way is None:
                way = self.strength*np.array([-math.sin(self.yaw), 0., -math.cos(self.yaw)])
            x.live.shove(way[0]*x.pace, way[2]*x.pace)            # m/s: as hard for its height, whatever that is
            self.held = None
        elif e.type == pg.MOUSEWHEEL:
            self.near = min(3., max(.25, self.near*.9**e.y))
        return True

    def run(self, frames=None):
        last, count = time.perf_counter(), 0
        while all([self.handle(e) for e in self.pg.event.get()]) and count != frames:
            now = time.perf_counter()
            real, last = now-last, now
            if not self.paused and real > 0:
                made = self.advance(min(real, 1/20))
                self.pace += .08*(min(made/real, 1.)-self.pace)
            self.draw()
            self.pg.display.flip()
            count += 1


def main(argv=None):
    ask = argparse.ArgumentParser(description="Every creature, live, in a window.")
    ask.add_argument("creatures", nargs="*", help="only these, by file name: dog red-fox member")
    ask.add_argument("--workers", type=int, help="cores to use (all of them)")
    given = ask.parse_args(argv)
    window = Window(workers=given.workers)
    window.fill(given.creatures or None)
    window.run()


if __name__ == "__main__":
    main()
