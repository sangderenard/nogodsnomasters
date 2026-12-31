"""The creature: one person as a Machine Sim object that any 3D package can also open.

    c = Creature(seed=7, mode="everyday")     a look drawn from the library, worn by the figure
    c.pose("Arms crossed")                    set in a pose, or
    c.request("Arms crossed"); c.tick(1/60)   asked for it, its joint drives doing the work
    c.save("someone.glb")                     glTF 2.0 with a VRM 1.0 humanoid: Blender, Unity, Unreal, Godot
    Creature.load("edited.glb")               its own file back, or any humanoid rig

A creature is its skeleton (rigid segments, pins and geared motors), a rig (the character file's own bones and
meshes) and the correspondence between them, so a rig from elsewhere moves on the same drives as its own.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass

import numpy as np

from . import body, fabric, gltf_io, law, poses
from .dynamics import Dynamics, Surface
from .look import LookLibrary, concept
from .skeleton import HEIGHT_M, VRM_BONES, Bone, Skeleton, axis_rotation, matrix, quaternion

EXPRESSIONS = {   # shape keys that make each expression
    "Natural relaxed smile": {"Smile": .55, "JawOpen": .10, "Squint": .15}, "Big genuine laugh": {"Smile": 1., "JawOpen": .75, "Squint": .55, "BrowUp": .25}, "Closed-mouth smile": {"Smile": .65, "Squint": .12},
    "Slight smirk": {"Smirk": .85, "Smile": .10, "Squint": .15}, "Looking unimpressed": {"Frown": .45, "Blink.L": .30, "Blink.R": .30, "BrowDown": .30}, "Playfully sticking out tongue": {"TongueOut": 1., "JawOpen": .42, "Smile": .5, "Squint": .35},
    "Pout": {"Pout": .95, "Frown": .2, "BrowUp": .15}, "Serious editorial expression": {"BrowDown": .30, "Squint": .20}, "Looking contemplative": {"BrowDown": .15, "Blink.L": .12, "Blink.R": .12},
    "Raised eyebrow": {"BrowUp.L": 1., "BrowDown": .15, "Smirk": .30}, "Eyes closed, smiling": {"Blink.L": 1., "Blink.R": 1., "Smile": .75}, "Mid-conversation expression": {"JawOpen": .38, "Smile": .20, "BrowUp": .30},
    "Looking surprised": {"EyesWide": 1., "BrowUp": 1., "JawOpen": .60}, "Soft dreamy expression": {"Blink.L": .28, "Blink.R": .28, "Smile": .22, "BrowUp": .15}, "Confident direct gaze": {"Squint": .25, "Smile": .15, "BrowDown": .12},
    "Looking away, distracted": {"BrowUp": .20, "JawOpen": .06}}
#: the camera about the subject: yaw, pitch (+ from above), distance factor, roll (degrees)
CAMERA = {"Straight-on eye-level": (0, 0, 1, 0), "Slightly above eye-level": (0, 12, 1, 0), "Slightly below eye-level": (0, -10, 1, 0), "High-angle photograph": (0, 32, 1, 0), "Low-angle photograph": (0, -22, 1, 0),
          "Three-quarter angle": (40, 2, 1, 0), "Side profile": (88, 0, 1, 0), "Over-the-shoulder angle": (148, 8, 1, 0), "Camera positioned slightly to the left": (-16, 0, 1, 0), "Camera positioned slightly to the right": (16, 0, 1, 0),
          "Looking down toward the camera": (0, -24, 1, 0), "Looking up toward the camera": (0, 28, 1, 0), "Shot from across the room": (8, 3, 1.9, 0), "Shot from a seated photographer’s perspective": (6, -13, 1.1, 0), "Slightly tilted candid angle": (14, 4, 1, 7)}
#: what is in frame: from the crown (margin over it, m) down to a bone, and where the subject sits across it
FRAMING = {"Extreme close-up beauty portrait": (.02, "Neck", 0), "Close-up face portrait": (.05, "UpperChest", 0), "Head and shoulders": (.08, "Chest", 0), "Chest-up": (.10, "Spine", 0), "Waist-up": (.12, "Hips", 0), "Hip-up": (.12, "UpperLeg.L", 0),
           "Three-quarter body": (.14, "LowerLeg.L", 0), "Full-body portrait": (.14, None, 0), "Wide environmental portrait": (.75, None, 0), "Centered composition": (.16, "UpperLeg.L", 0), "Subject positioned on the left": (.16, "Hips", -.22),
           "Subject positioned on the right": (.16, "Hips", .22), "Subject positioned off-center": (.18, "UpperLeg.L", .15), "Rule-of-thirds composition": (.16, "Hips", -.167), "Candid cropped composition": (-.03, "Hips", .08),
           "Subject in foreground with blurred background": (.10, "Hips", 0), "Portrait with generous negative space": (.55, "Hips", .24), "Over-the-shoulder composition": (.12, "Spine", .1)}
#: the key light: yaw, height (degrees), linear colour, lux
SUN, WARM, COOL = (1., .93, .82), (1., .72, .45), (.70, .83, 1.)
LIGHT = {"Soft natural daylight": (25, 45, (1., .98, .95), 700), "Direct afternoon sunlight": (40, 40, SUN, 1100), "Golden-hour sunlight": (65, 12, (1., .66, .36), 800), "Overcast diffused daylight": (0, 75, (.92, .96, 1.), 550),
         "Window light from the left": (-75, 20, (1., .98, .95), 750), "Window light from the right": (75, 20, (1., .98, .95), 750), "Backlit sunlight": (165, 25, SUN, 1100), "Warm indoor lighting": (20, 60, WARM, 450), "Cool indoor lighting": (-20, 60, COOL, 450),
         "Soft studio lighting": (35, 35, (1., 1., 1.), 800), "Dramatic directional lighting": (80, 30, (1., .97, .92), 1000), "Rembrandt lighting": (48, 45, (1., .94, .86), 850), "Ring light": (0, 0, (1., 1., 1.), 800), "Direct on-camera flash": (0, 4, (1., 1., 1.), 1300),
         "Harsh vintage flash": (4, 10, (1., .95, .86), 1500), "Neon lighting": (-60, 10, (1., .25, .75), 650), "Candlelight": (15, -15, (1., .55, .22), 260), "Moody low-key lighting": (70, 35, (.95, .93, 1.), 380), "Bright high-key lighting": (10, 50, (1., 1., 1.), 1400),
         "Sunset lighting": (80, 6, (1., .48, .25), 700), "Blue-hour lighting": (-30, 50, (.42, .60, 1.), 380), "Mixed ambient lighting": (-35, 35, (1., .85, .75), 550)}


@dataclass(frozen=True)
class TickEnvelope:
    """Machine Sim's tick, as mechanical_creature.TickEnvelope has it."""
    tick: int
    dt: float
    subdt: float
    substeps: int


class Creature:
    def __init__(self, look=None, *, figure=None, seed=None, mode=None, locks=None, tensors="compiled", library=None):
        self.library = library or LookLibrary()
        self.figure = figure or body.Figure()
        self.look = dict(look) if look is not None else self.library.draw(seed, mode=mode, locks=locks)
        for category, option in self.look.items():
            self.library.check(category, option)
        self.skeleton = Skeleton().scaled(self.figure.height_m/HEIGHT_M)
        self.tensors, self.rig, self.stands_for = tensors, None, None
        self._dynamics, self.recording = None, None
        self.clips = []
        self.pose(self.look.get("pose") or "Standing, arms relaxed")

    # ------------------------------------------------------------------------------------ the look
    def reroll(self, seed=None, *, keep=(), mode=None):
        """Another look, with these categories locked as they are."""
        self.look = self.library.draw(seed, mode=mode, locks={c: self.look[c] for c in keep})
        self.pose(self.look.get("pose") or self.posed)
        return self.look

    def concept(self):
        return concept(self.look)

    @property
    def expression(self):
        return EXPRESSIONS.get(self.look.get("expression"), {})

    # ------------------------------------------------------------------------------------ the pose
    def _solve(self, pose):
        return poses.solve(self.skeleton, pose, poses.GAZE.get(self.look.get("expression"), (0, 0)))

    def pose(self, pose):
        """Set down in a pose, at rest."""
        placed = self._solve(pose)
        self.posed = pose if isinstance(pose, str) else "custom"
        self.holds = (poses.POSES[pose] if isinstance(pose, str) else pose).holds
        self.angles, self.root, self.turn, self.surfaces, self.missed = placed.angles, placed.root, placed.turn, placed.surfaces, placed.missed
        if self._dynamics:
            self._dynamics.surfaces = self.surfaces
            self._dynamics.place(self.angles, self.root, self.turn)
        return self

    def set_joint(self, pin, degrees):
        """One pin's angle, by name: "UpperArm.L/z". Inside its stops, whatever is asked."""
        k = self.skeleton.pin_index[pin]
        self.angles[k] = np.clip(math.radians(degrees), self.skeleton.lower[k], self.skeleton.upper[k])

    # --------------------------------------------------------------------------------- the kinetics
    @property
    def dynamics(self):
        if self._dynamics is None:
            self._dynamics = Dynamics(self.skeleton, self.surfaces, tensors=self.tensors)
            self._dynamics.place(self.angles, self.root, self.turn)
        return self._dynamics

    def request(self, pose):
        """Ask the drives for a pose; tick() is what gets it there."""
        self.dynamics.request(self._solve(pose).angles if not isinstance(pose, np.ndarray) else pose)
        return self

    def tick(self, envelope):
        """Advance by a TickEnvelope, or by seconds."""
        d = self.dynamics
        dt, substeps = (envelope.dt, envelope.substeps) if hasattr(envelope, "substeps") else (float(envelope), max(1, math.ceil(float(envelope)*240)))
        d.step(dt, substeps)
        self.angles, self.root, self.turn = d.angles.copy(), d.root.copy(), d.turn.copy()
        if self.recording is not None:
            self.recording.append((self.recording[-1][0]+dt, self.angles, self.root, self.turn))
        return self

    def record(self):
        self.recording = [(0., self.angles.copy(), self.root.copy(), self.turn.copy())]

    def stop_recording(self, name="Take"):
        """The motion since record(), as a clip that goes out with the file."""
        taken, self.recording = self.recording, None
        self.clips.append((name, *(np.array([row[i] for row in taken]) for i in range(4))))

    def mechanical_record(self, identity="creature"):
        """The Machine Sim record: the skeleton's graph and the mechanical-creature roles it fills."""
        return {"identity": identity, "structure": {"graph_identity": f"{identity}/skeleton", "graph": self.skeleton.graph(identity)},
                "actuators": [{"identity": f"{identity}/motor-{p.identity.replace('/', '-')}", "target": p.identity, "rate_limit": p.stage.rate} for p in self.skeleton.pins],
                "contact_surfaces": {"service_identity": f"{identity}/contacts", "evaluation_scope": "entity-local-candidates-only"}}

    # ------------------------------------------------------------------------------ the character file
    def camera(self):
        """The look's framing and angle on the pose, as a glTF camera."""
        yaw, pitch, away, roll = CAMERA[self.look.get("camera_angle") or "Straight-on eye-level"]
        margin, last, across = FRAMING[self.look.get("framing") or "Full-body portrait"]
        k, s = self.skeleton.height/HEIGHT_M, self.skeleton
        rotations, at = s.forward(self.angles, self.root, self.turn)
        head = s.index["Head"]
        crown = at[head] + rotations[head] @ [0, .19*k, .02*k]
        top = crown[1]+margin*k
        low = at[:, 1].min()-.08*k if last is None else min(at[s.index[last]][1]-.02*k, crown[1]-.24*k)
        yfov, aspect = math.radians(28), 4/5
        distance = max(top-low, .30*k)/2/math.tan(yfov/2)*away+.12*k
        turn = axis_rotation((0, 1, 0), math.radians(yaw)) @ axis_rotation((1, 0, 0), math.radians(-pitch)) @ axis_rotation((0, 0, 1), math.radians(roll))
        aim = np.array([.5*(crown[0]+at[0][0]) if last is None else crown[0], (top+low)/2, crown[2]])
        wide = 2*distance*math.tan(yfov/2)*aspect
        aim = aim-turn[:, 0]*across*wide
        return {"at": [float(v) for v in aim+turn[:, 2]*distance], "turn": [float(v) for v in quaternion(turn)], "yfov": yfov, "aspect": aspect}

    def light(self):
        yaw, up, color, lux = LIGHT[self.look.get("lighting") or "Soft natural daylight"]
        turn = axis_rotation((0, 1, 0), math.radians(yaw)) @ axis_rotation((1, 0, 0), math.radians(-up))
        return {"turn": [float(v) for v in quaternion(turn)], "color": list(color), "intensity": lux/250}

    def character(self):
        """The rig: its own body dressed in the look, or the character it was loaded from."""
        if self.rig is None:
            meshes, materials, images = body.build(self.look, self.figure, self.holds)
            for mesh in meshes:
                mesh.target_weights = [self.expression.get(name, 0.) for name in mesh.target_names]
            textures = [{"source": i, "sampler": 0} for i in range(len(images))]
            rig = gltf_io.Character([(b.name, p, h) for b, p, h in zip(self.skeleton.bones, self.skeleton.parent, self.skeleton.heads)], meshes, materials, images, textures, [{"wrapS": 10497, "wrapT": 10497}])
            return rig, {i: i for i in range(len(self.skeleton.bones))}
        return self.rig, self.stands_for

    def _clip(self, name, times, angles, roots, turns, rig, stands_for):
        """A run of pin angles as the rig's own bones turning."""
        heads, out, places = [at for _, _, at in rig.bones], np.zeros((len(times), len(rig.bones), 4)), np.zeros((len(times), 3))
        for k in range(len(times)):
            rotations, positions = self.skeleton.forward(angles[k], roots[k], turns[k])
            world = []
            for i, (_, parent, _) in enumerate(rig.bones):
                above = world[parent] if parent >= 0 else np.eye(3)
                world.append(rotations[stands_for[i]] if i in stands_for else above)
                out[k, i] = quaternion(above.T @ world[-1])
            # the first bone may sit above the hips (an armature's root): carry the hips to their place
            hips = next(i for i, j in sorted(stands_for.items()) if j == 0)
            offset, i = np.zeros(3), hips
            while (parent := rig.bones[i][1]) >= 0:
                offset += world[parent] @ (heads[i]-heads[parent])
                i = parent
            places[k] = positions[0]-offset
        return gltf_io.Clip(name, np.asarray(times, float), out, places)

    def fabrics(self):
        """Which parts are cloth: (mesh, material, profile name, share of it held in place)."""
        rig, _ = self.character()
        return [(m.name, rig.materials[p.material].get("name"), p.fabric, None if p.hold is None else round(float(np.mean(p.hold)), 3)) for m in rig.meshes for p in m.primitives if p.fabric]

    def _drape(self, rig, pose, seconds):
        """The cloth relaxed into the pose, as a "Drape" shape key on every garment that has any."""
        turns, places = gltf_io.pose_matrices(rig, pose.rotations[0], pose.root[0])
        wardrobe = fabric.Wardrobe(rig)
        relaxed = {id(p): at for (_, p), at in zip(wardrobe.garments, wardrobe.settle(turns, places, seconds))}
        for mesh in {id(m): m for m, _ in wardrobe.garments}.values():
            if "Drape" not in mesh.target_names:
                mesh.target_names, mesh.target_weights = [*mesh.target_names, "Drape"], [*mesh.target_weights, 0.]
                for p in mesh.primitives:
                    p.targets = [*p.targets, np.zeros_like(p.positions)]
            k = mesh.target_names.index("Drape")
            for p in mesh.primitives:
                p.targets[k] = fabric.unskin(rig, p, turns, places, relaxed[id(p)]) if id(p) in relaxed else np.zeros_like(p.positions)

    def export(self, *, moves=True, drape=None):
        """The Character that save() writes: the pose first, then what was recorded, then the stock moves.

        `drape`: seconds the cloth is given to settle into the pose; 0 leaves it as the skeleton carries it.
        By default it settles wherever Turing is alongside."""
        rig, stands_for = self.character()
        clips = [self._clip("Pose", [0., 1.], [self.angles]*2, [self.root]*2, [self.turn]*2, rig, stands_for)]
        clips += [self._clip(*clip, rig, stands_for) for clip in self.clips]
        if moves:
            for name, (times, angles, roots) in poses.clips(self.skeleton).items():
                if name not in {c[0] for c in self.clips}:
                    clips.append(self._clip(name, times, angles, roots, [np.eye(3)]*len(times), rig, stands_for))
        rig.clips = clips
        if drape is None:
            drape = .6 if law.turing() else 0
        if drape and any(p.fabric for m in rig.meshes for p in m.primitives):
            self._drape(rig, clips[0], drape)
        for mesh in rig.meshes:
            if "Drape" in mesh.target_names:           # it belongs to the pose, and to no other clip
                k = mesh.target_names.index("Drape")
                for clip in clips:
                    clip.shapes[mesh.name] = [float(clip is clips[0]) if i == k else w for i, w in enumerate(mesh.target_weights)]
        rig.extras = {"schema": "creature-v1", "look": self.look, "figure": asdict(self.figure), "pose": self.posed, "angles_deg": {p.identity: round(math.degrees(a), 4) for p, a in zip(self.skeleton.pins, self.angles) if abs(a) > 1e-6},
                      "root": [float(v) for v in self.root], "turn": [float(v) for v in quaternion(self.turn)], "own_body": self.rig is None}
        return rig

    def save(self, path, *, name="Creature", authors=("SpeakToMe",), drape=None):
        """A .glb or .vrm. Blender opens it with File > Import > glTF 2.0; VRM applications open it as an avatar."""
        gltf_io.write(self.export(drape=drape), path, name=name, authors=authors, camera=self.camera(), light=self.light())
        return path

    @classmethod
    def load(cls, source, *, tensors="compiled"):
        """A creature from a character file: one of these, one edited in Blender, or any humanoid rig."""
        rig = gltf_io.read(source)
        note = rig.extras if rig.extras.get("schema") == "creature-v1" else {}
        self = cls.__new__(cls)
        self.library, self.tensors, self._dynamics, self.recording, self.clips = LookLibrary(), tensors, None, None, []
        self.look = note.get("look", {})
        self.figure = body.Figure(**note["figure"]) if note else body.Figure()
        by_name = {name: i for i, (name, _, _) in enumerate(rig.bones)}
        ours = {role: bone for bone, role in VRM_BONES.items()}
        found = {ours[role]: by_name[name] for role, name in rig.vrm.items() if role in ours and name in by_name}
        needed = [b for b in ("Hips", "Spine", "Head", *(f"{n}.{s}" for s in "LR" for n in ("UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot"))) if b not in found]
        if needed:
            raise ValueError(f"this rig has no bone that reads as {', '.join(needed)}; anybody.load takes a body of any shape")
        _face_front(rig, found)
        _straighten(rig, found)
        self.skeleton = _fit(rig, found)
        self.stands_for = {i: self.skeleton.index[name] for name, i in found.items()}
        self.rig = rig
        self.figure.height_m = self.skeleton.height
        if self.look:                                # a package that dropped the notes kept the materials' names
            woven = body.cloths(self.look)
            for mesh in rig.meshes:
                for p in mesh.primitives:
                    p.fabric = p.fabric or woven.get(rig.materials[p.material].get("name", "").split(".")[0])
        for clip in rig.clips:
            angles, roots, turns = self._read_clip(clip)
            self.clips.append((clip.name, clip.times, angles, roots, turns))
        self.posed, self.holds, self.missed = note.get("pose", "Rest"), None, {}
        first = next((c for c in self.clips if c[0] == "Pose"), None)
        if first:
            self.angles, self.root, self.turn = first[2][0].copy(), first[3][0].copy(), first[4][0].copy()
            self.clips.remove(first)
        else:
            self.angles, self.root, self.turn = np.clip(np.zeros(len(self.skeleton.pins)), self.skeleton.lower, self.skeleton.upper), self.skeleton.heads[0].copy(), np.eye(3)
        self.surfaces = [Surface(self.skeleton.floor)]
        if self.posed in poses.POSES:
            self.surfaces = self._solve(self.posed).surfaces
        return self

    def _read_clip(self, clip):
        """The rig's motion as pin angles, each segment turned as near as its own pins allow."""
        s, bone_of = self.skeleton, {j: i for i, j in self.stands_for.items()}
        angles, roots, turns, last = [], [], [], None
        for k in range(len(clip.times)):
            world, at = gltf_io.pose_matrices(self.rig, clip.rotations[k], clip.root[k])
            q, reached = np.zeros(len(s.pins)), {}
            for i, parent in enumerate(s.parent):
                above = reached[parent] if parent >= 0 else np.eye(3)
                target = world[bone_of[i]] if i in bone_of else above
                if parent < 0:
                    reached[i] = target
                    continue
                pins = s.pins_of[i]
                if pins:
                    q[pins], _ = s.solve_bone(i, above.T @ target, None if last is None else last[pins])
                reached[i] = above @ s.bone_rotation(i, q)
            last = q
            angles.append(q), roots.append(at[bone_of[0]]), turns.append(world[bone_of[0]])
        return np.array(angles), np.array(roots), np.array(turns)


# ------------------------------------------------------------------------------------- foreign rigs
def _bake(rig, turns):
    """Make a posed rig its own rest pose: vertices, joints and clips rewritten for it."""
    root = np.asarray(rig.bones[0][2], float)
    world, places = gltf_io.pose_matrices(rig, np.array([quaternion(t) for t in turns]), root)
    for mesh in rig.meshes:
        for p in mesh.primitives:
            blend = np.einsum("vk,vkij->vij", p.weights, world[p.joints])
            p.targets = [np.einsum("vij,vj->vi", blend, t) for t in p.targets]
            p.positions, p.normals = gltf_io.skinned(rig, p, world, places)
    for clip in rig.clips:
        for k in range(len(clip.times)):
            moved, _ = gltf_io.pose_matrices(rig, clip.rotations[k], clip.root[k])
            fresh = [m @ w.T for m, w in zip(moved, world)]
            for i, (_, parent, _) in enumerate(rig.bones):
                clip.rotations[k, i] = quaternion((fresh[parent].T if parent >= 0 else np.eye(3)) @ fresh[i])
    rig.bones = [(name, parent, places[i].copy()) for i, (name, parent, _) in enumerate(rig.bones)]


def _between(a, b):
    """The smallest rotation from one direction to another."""
    a, b = a/np.linalg.norm(a), b/np.linalg.norm(b)
    axis, c = np.cross(a, b), float(a@b)
    s = np.linalg.norm(axis)
    if s < 1e-9:
        return np.eye(3) if c > 0 else axis_rotation((0, 1, 0), math.pi)
    return axis_rotation(axis/s, math.atan2(s, c))


def _face_front(rig, found):
    """Turn a rig that faces another way to face +Z, its left at +X."""
    at = lambda name: np.asarray(rig.bones[found[name]][2])
    left = at("UpperLeg.L")-at("UpperLeg.R")
    yaw = math.atan2(left[2], left[0])
    if abs(yaw) > .02:
        turns = [np.eye(3)]*len(rig.bones)
        turns[0] = axis_rotation((0, 1, 0), yaw)
        _bake(rig, turns)


def _straighten(rig, found):
    """Bring an A-pose, or a relaxed one, to the T-pose every angle here is measured from."""
    turns, world, moved = [], [], False
    aims = {}
    for side, x in (("L", 1.), ("R", -1.)):
        aims[found[f"UpperArm.{side}"]] = found[f"LowerArm.{side}"], np.array([x, 0, 0])
        aims[found[f"LowerArm.{side}"]] = found[f"Hand.{side}"], np.array([x, 0, 0])
    for i, (_, parent, at) in enumerate(rig.bones):
        above = world[parent] if parent >= 0 else np.eye(3)
        mine = above
        if i in aims:
            child, way = aims[i]
            span = np.asarray(rig.bones[child][2])-at
            if math.acos(np.clip(span@way/np.linalg.norm(span), -1, 1)) > .02:
                mine, moved = _between(span, way), True
        world.append(mine)
        turns.append(above.T @ mine)
    if moved:
        _bake(rig, turns)


def _fit(rig, found):
    """Our skeleton at the rig's own joints; a bone the rig does not have keeps its place from ours."""
    own = Skeleton()
    size = (rig.bones[found["Head"]][2][1]-rig.bones[found["Foot.L"]][2][1])/(own.heads[own.index["Head"]][1]-own.heads[own.index["Foot.L"]][1])
    heads = np.zeros_like(own.heads)
    for i, b in enumerate(own.bones):
        heads[i] = rig.bones[found[b.name]][2] if b.name in found else heads[own.parent[i]]+size*(own.heads[i]-own.heads[own.parent[i]])
    bones = []
    for i, b in enumerate(own.bones):
        child = {"Hips": "Spine", "Spine": "Chest", "Chest": "UpperChest", "UpperChest": "Neck", "Neck": "Head"}.get(b.name) or next((c.name for c in own.bones if c.parent == b.name), None)
        tail = heads[own.index[child]] if child and b.name != "Head" else heads[i]+size*(np.asarray(b.tail)-b.head)
        bones.append(Bone(b.name, b.parent, tuple(map(float, heads[i])), b.stages, b.mass_fraction, tuple(map(float, tail)), b.radius*size))
    return Skeleton(bones, mass_kg=own.mass_kg*size**3)
