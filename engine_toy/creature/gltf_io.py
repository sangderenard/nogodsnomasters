"""Characters in and out of glTF 2.0: one GLB with a skinned mesh, shape keys, clips, camera and light.

glTF is what Blender, Godot, Unity, Unreal and three.js all read, and a VRM 1.0 avatar is a glTF with its
humanoid bones named; `write` does both at once, so the same file opens as either.

Reading brings any humanoid rig into one form: every joint's rest frame parallel to the world, vertices in
model space at rest. A file whose bones carry rest rotations (Blender, Mixamo) is turned into that form once,
here, and its clips with it, so nothing after this has to know where a character came from.
"""
from __future__ import annotations

import base64
import json
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

import numpy as np

from .skeleton import VRM_BONES, matrix, quaternion

GENERATOR = "SpeakToMe character creature"
COMPONENTS = {5120: "<i1", 5121: "<u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
SUPPORTED = {"KHR_lights_punctual", "KHR_materials_unlit", "KHR_materials_sheen", "KHR_materials_specular", "KHR_materials_ior",
             "KHR_materials_clearcoat", "KHR_materials_transmission", "KHR_materials_emissive_strength", "KHR_texture_transform",
             "VRMC_vrm", "VRMC_springBone", "VRMC_materials_mtoon", "VRMC_node_constraint"}


@dataclass
class Primitive:
    positions: np.ndarray
    normals: np.ndarray
    faces: np.ndarray               # (n, 3)
    joints: np.ndarray              # (vertices, 4), into Character.bones
    weights: np.ndarray
    material: int
    uv: np.ndarray | None = None
    targets: list = field(default_factory=list)       # position deltas, one per Mesh.target_names
    fabric: str | None = None                         # its fabric profile, if it is cloth
    hold: np.ndarray | None = None                    # how firmly each vertex is held to the body, 0..1
    unposed: np.ndarray | None = None                 # where the vertices were when the skin was bound


@dataclass
class Mesh:
    name: str
    primitives: list
    target_names: list = field(default_factory=list)
    target_weights: list = field(default_factory=list)


@dataclass
class Clip:
    name: str
    times: np.ndarray
    rotations: np.ndarray           # (keys, bones, 4), each bone's turn from rest in its parent's frame
    root: np.ndarray                # (keys, 3), the first bone's position
    shapes: dict = field(default_factory=dict)        # mesh name -> its shape key weights through the clip
    places: np.ndarray = None       # (keys, bones, 3): where each bone is in its parent's frame, for a body whose bones also move
    sizes: np.ndarray = None        # (keys, bones, 3): and how large


@dataclass
class Character:
    bones: list                     # (name, parent index or -1, rest position)
    meshes: list
    materials: list                 # glTF material records
    images: list = field(default_factory=list)        # (mime type, bytes)
    textures: list = field(default_factory=list)      # glTF texture records
    samplers: list = field(default_factory=list)
    clips: list = field(default_factory=list)
    extras: dict = field(default_factory=dict)
    vrm: dict = field(default_factory=dict)           # humanoid role -> bone name
    folded: np.ndarray | None = None                  # (bones, 4, 4): from the shape it was bound in to this one, if they differ


class _Buffer:
    def __init__(self):
        self.data, self.views, self.accessors = bytearray(), [], []

    def view(self, raw, target=None):
        self.data.extend(bytes(-len(self.data) % 4))
        self.views.append({"buffer": 0, "byteOffset": len(self.data), "byteLength": len(raw), **({"target": target} if target else {})})
        self.data.extend(raw)
        return len(self.views)-1

    def add(self, values, kind, dtype="<f4", target=None, bounds=False):
        values = np.asarray(values, dtype)
        flat = values.reshape(len(values), -1)
        code = next(c for c, d in COMPONENTS.items() if d == dtype)
        entry = {"bufferView": self.view(values.tobytes(), target), "componentType": code, "count": len(values), "type": kind}
        if bounds:
            entry.update(min=flat.min(0).tolist(), max=flat.max(0).tolist())
        self.accessors.append(entry)
        return len(self.accessors)-1


def pack(document, binary):
    binary = bytes(binary) + bytes(-len(binary) % 4)
    document = {**document, "buffers": [{"byteLength": len(binary)}]}
    header = json.dumps(document, separators=(",", ":"), ensure_ascii=False).encode()
    header += b" "*(-len(header) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28+len(header)+len(binary), len(header), b"JSON") + header
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)


#: a VRM expression, and the shape keys that make it
VRM_EXPRESSIONS = {"happy": {"Smile": 1.}, "angry": {"BrowDown": 1., "Pout": .3}, "sad": {"Frown": 1., "BrowUp": .4}, "relaxed": {"Smile": .4, "Blink.L": .3, "Blink.R": .3},
                   "surprised": {"BrowUp": 1., "JawOpen": .6, "EyesWide": 1.}, "aa": {"JawOpen": 1.}, "ou": {"JawOpen": .35, "Pout": 1.}, "oh": {"JawOpen": .6, "Pout": .6},
                   "ih": {"JawOpen": .3, "Smile": .3}, "ee": {"JawOpen": .2, "Smile": .6}, "blink": {"Blink.L": 1., "Blink.R": 1.}, "blinkLeft": {"Blink.L": 1.}, "blinkRight": {"Blink.R": 1.}}


def write(character, path=None, *, name="Creature", authors=("SpeakToMe",), camera=None, light=None):
    """One GLB. Returns its bytes, and writes them when given a path (.glb or .vrm, the same file)."""
    buffer = _Buffer()
    heads = np.array([at for _, _, at in character.bones])
    nodes = []
    for i, (bone, parent, at) in enumerate(character.bones):
        local = at if parent < 0 else np.asarray(at)-heads[parent]
        nodes.append({"name": bone, "translation": [float(v) for v in local]})
    roots = []
    for i, (_, parent, _) in enumerate(character.bones):
        roots.append(i) if parent < 0 else nodes[parent].setdefault("children", []).append(i)
    count = len(nodes)
    # a named parent for the bones: Blender calls the armature after it
    nodes.append({"name": name, "children": roots})
    scene = [count]
    unbind = np.tile(np.eye(4), (count, 1, 1))
    unbind[:, 3, :3] = -heads                         # column-major: the last row is the translation
    skin = {"name": name, "joints": list(range(count)), "skeleton": count, "inverseBindMatrices": buffer.add(unbind.reshape(-1, 16), "MAT4")}
    meshes, mesh_nodes = [], {}
    for mesh in character.meshes:
        primitives = []
        for p in mesh.primitives:
            attributes = {"POSITION": buffer.add(p.positions, "VEC3", target=34962, bounds=True), "NORMAL": buffer.add(p.normals, "VEC3", target=34962)}
            if p.uv is not None:
                attributes["TEXCOORD_0"] = buffer.add(p.uv, "VEC2", target=34962)
            wide = "<u2" if count > 255 else "<u1"
            attributes["JOINTS_0"] = buffer.add(p.joints, "VEC4", wide, 34962)
            attributes["WEIGHTS_0"] = buffer.add(p.weights, "VEC4", target=34962)
            if p.hold is not None:
                attributes["_FABRIC_HOLD"] = buffer.add(p.hold, "SCALAR", target=34962)
            entry = {"attributes": attributes, "indices": buffer.add(p.faces.reshape(-1), "SCALAR", "<u4", 34963), "material": p.material}
            if mesh.target_names:
                entry["targets"] = [{"POSITION": buffer.add(t, "VEC3", target=34962, bounds=True)} for t in p.targets]
            primitives.append(entry)
        record = {"name": mesh.name, "primitives": primitives}
        if mesh.target_names:
            record.update(weights=[float(w) for w in mesh.target_weights], extras={"targetNames": mesh.target_names})
        scene.append(len(nodes))
        mesh_nodes[mesh.name] = len(nodes)
        nodes.append({"name": mesh.name, "mesh": len(meshes), "skin": 0})
        meshes.append(record)
    animations = []
    for clip in character.clips:
        when = buffer.add(clip.times, "SCALAR", bounds=True)
        channels, samplers = [], []

        def track(node, way, values, kind):
            channels.append({"sampler": len(samplers), "target": {"node": node, "path": way}})
            samplers.append({"input": when, "output": buffer.add(values, kind), "interpolation": "LINEAR"})

        for i in range(count):
            turns = np.array(clip.rotations[:, i], float)
            for k in range(1, len(turns)):                # the short way round between keys
                if turns[k] @ turns[k-1] < 0:
                    turns[k] *= -1
            if np.abs(turns-[0, 0, 0, 1]).max() > 1e-7:
                track(i, "rotation", turns, "VEC4")
            if clip.places is not None and np.ptp(np.concatenate([clip.places[:, i], [nodes[i]["translation"]]]), axis=0).max() > 1e-7 and i != roots[0]:
                track(i, "translation", clip.places[:, i], "VEC3")
            if clip.sizes is not None and np.abs(clip.sizes[:, i]-1).max() > 1e-7:
                track(i, "scale", clip.sizes[:, i], "VEC3")
        track(roots[0], "translation", clip.root, "VEC3")
        for mesh, weights in clip.shapes.items():
            track(mesh_nodes[mesh], "weights", np.tile(weights, (len(clip.times), 1)).reshape(-1), "SCALAR")
        animations.append({"name": clip.name, "channels": channels, "samplers": samplers})
    document = {"asset": {"version": "2.0", "generator": GENERATOR}, "scene": 0, "skins": [skin], "meshes": meshes, "materials": character.materials}
    used = ["VRMC_vrm"]
    if camera:
        document["cameras"] = [{"name": "Camera", "type": "perspective", "perspective": {"yfov": camera["yfov"], "aspectRatio": camera["aspect"], "znear": .05, "zfar": 100.}}]
        scene.append(len(nodes))
        nodes.append({"name": "Camera", "camera": 0, "translation": camera["at"], "rotation": camera["turn"]})
    extensions = {}
    if light:
        used.append("KHR_lights_punctual")
        extensions["KHR_lights_punctual"] = {"lights": [{"name": "Key", "type": "directional", "color": light["color"], "intensity": light["intensity"]}]}
        scene.append(len(nodes))
        nodes.append({"name": "Key", "rotation": light["turn"], "extensions": {"KHR_lights_punctual": {"light": 0}}})
    roles = character.vrm or {role: bone for bone, role in VRM_BONES.items()}
    place = {bone: i for i, (bone, _, _) in enumerate(character.bones)}
    face = next((m for m in character.meshes if m.target_names), None)
    preset = {}
    for expression, keys in VRM_EXPRESSIONS.items() if face else ():
        if set(keys) <= set(face.target_names):
            preset[expression] = {"morphTargetBinds": [{"node": mesh_nodes[face.name], "index": face.target_names.index(k), "weight": w} for k, w in keys.items()]}
    extensions["VRMC_vrm"] = {"specVersion": "1.0", "meta": {"name": name, "version": "1", "authors": list(authors), "licenseUrl": "https://vrm.dev/licenses/1.0/"},
                              "humanoid": {"humanBones": {role: {"node": place[bone]} for role, bone in roles.items() if bone in place}},
                              "expressions": {"preset": preset}}
    # the whole record as one string: tools that edit a scene carry a string through untouched
    document["scenes"] = [{"name": name, "nodes": scene, "extras": {"creature": json.dumps(character.extras, ensure_ascii=False)}}]
    if animations:
        document["animations"] = animations
    if character.images:
        document["images"] = [{"mimeType": mime, "bufferView": buffer.view(raw)} for mime, raw in character.images]
        document["textures"] = character.textures
        if character.samplers:
            document["samplers"] = character.samplers
    used += sorted({e for m in character.materials for e in m.get("extensions", ())})
    document.update(nodes=nodes, bufferViews=buffer.views, accessors=buffer.accessors, extensions=extensions, extensionsUsed=used)
    data = pack(document, buffer.data)
    if path is not None:
        Path(path).write_bytes(data)
    return data


# --------------------------------------------------------------------------------------------- reading
_ALIASES = {"pelvis": "hips", "spine1": "chest", "spine2": "upperChest", "arm": "UpperArm", "forearm": "LowerArm", "upleg": "UpperLeg", "leg": "LowerLeg",
            "thigh": "UpperLeg", "shin": "LowerLeg", "calf": "LowerLeg", "clavicle": "Shoulder", "toebase": "Toes", "toe": "Toes", "wrist": "Hand",
            "ankle": "Foot", "elbow": "LowerArm", "knee": "LowerLeg", "hip": "UpperLeg", "collar": "Shoulder", "ball": "Toes"}


def humanoid_role(name):
    """The VRM role a bone's name spells, in Blender's, Mixamo's, Unreal's or VRM's own convention, or None."""
    text = re.sub(r"^.*[:|]", "", name)
    side = ""
    for pattern, sides in ((r"^(left|right)[ _.]?(?=.)", {"left": "left", "right": "right"}), (r"[ _.]([lr])$", {"l": "left", "r": "right"}), (r"[ _.]?(left|right)$", {"left": "left", "right": "right"})):
        if found := re.search(pattern, text, re.I):
            side = sides[found.group(1).lower()]
            text = text[:found.start()] + text[found.end():]
            break
    key = re.sub(r"[ _.]", "", text).lower()
    stem = _ALIASES.get(key, key)
    # Mixamo numbers its fingers' joints from the palm; its thumb starts at the metacarpal
    if found := re.fullmatch(r"(?:hand)?(thumb|index|middle|ring|pinky|little)([123])", key):
        finger = "little" if found[1] == "pinky" else found[1]
        stem = finger + (("Metacarpal", "Proximal", "Distal") if finger == "thumb" else ("Proximal", "Intermediate", "Distal"))[int(found[2])-1]
    role = (side + stem[0].upper() + stem[1:] if side else stem) if stem else ""
    return {r.lower(): r for r in VRM_BONES.values()}.get(role.lower())


class _Reader:
    def __init__(self, source):
        path = None if isinstance(source, (bytes, bytearray)) else Path(source)
        raw = bytes(source) if path is None else path.read_bytes()
        blob = None
        if raw[:4] == b"glTF":
            _, version, size = struct.unpack_from("<4sII", raw)
            if version != 2 or size > len(raw):
                raise ValueError("not a whole glTF 2.0 binary")
            at, chunks = 12, {}
            while at+8 <= size:
                length, tag = struct.unpack_from("<I4s", raw, at)
                chunks.setdefault(tag, raw[at+8:at+8+length])
                at += 8+length
            self.doc, blob = json.loads(chunks[b"JSON"]), chunks.get(b"BIN\0")
        else:
            self.doc = json.loads(raw)
        if missing := set(self.doc.get("extensionsRequired", ())) - SUPPORTED:
            raise ValueError(f"this file cannot be read without {', '.join(sorted(missing))}: export it uncompressed")
        self.path = path
        self.buffers = [blob if "uri" not in b else self.uri(b["uri"]) for b in self.doc.get("buffers", ())]

    def uri(self, uri):
        if uri.startswith("data:"):
            return base64.b64decode(uri.partition(",")[2])
        if self.path is None:
            raise ValueError(f"{uri} is a file beside the glTF; read it from its path")
        folder = self.path.parent.resolve()
        beside = (folder / unquote(uri)).resolve()
        if not beside.is_relative_to(folder):
            raise ValueError(f"{uri} is outside the glTF's own folder")
        return beside.read_bytes()

    def view(self, index):
        v = self.doc["bufferViews"][index]
        start = v.get("byteOffset", 0)
        return self.buffers[v["buffer"]][start:start+v["byteLength"]], v.get("byteStride")

    def read(self, index):
        a = self.doc["accessors"][index]
        dtype, width, count = np.dtype(COMPONENTS[a["componentType"]]), WIDTHS[a["type"]], a["count"]
        if "bufferView" in a:
            raw, stride = self.view(a["bufferView"])
            row = dtype.itemsize*width
            out = np.ndarray((count, width), dtype, raw, a.get("byteOffset", 0), (stride or row, dtype.itemsize)).copy()
        else:
            out = np.zeros((count, width), dtype)
        if sparse := a.get("sparse"):
            where, _ = self.view(sparse["indices"]["bufferView"])
            what, _ = self.view(sparse["values"]["bufferView"])
            rows = np.frombuffer(where, COMPONENTS[sparse["indices"]["componentType"]], sparse["count"], sparse["indices"].get("byteOffset", 0))
            out[rows] = np.frombuffer(what, dtype, sparse["count"]*width, sparse["values"].get("byteOffset", 0)).reshape(-1, width)
        if a.get("normalized"):
            return np.maximum(out / np.iinfo(dtype).max, -1.)
        return out


def _local(node):
    if "matrix" in node:
        return np.array(node["matrix"], float).reshape(4, 4).T
    m = np.eye(4)
    m[:3, :3] = matrix(node.get("rotation", (0, 0, 0, 1))) * np.array(node.get("scale", (1, 1, 1)), float)
    m[:3, 3] = node.get("translation", (0, 0, 0))
    return m


def _turn_of(m):
    u, _, vt = np.linalg.svd(m[:3, :3])
    r = u @ vt
    return r if np.linalg.det(r) > 0 else u @ np.diag([1, 1, -1]) @ vt


def read(source):
    """A Character from a .glb, .gltf or .vrm: path or bytes."""
    reader = _Reader(source)
    doc = reader.doc
    nodes = doc.get("nodes", [])
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", ())}
    world = {}

    def place(i):
        if i not in world:
            world[i] = _local(nodes[i]) if i not in parent else place(parent[i]) @ _local(nodes[i])
        return world[i]

    skins = doc.get("skins", ())
    used = {j for s in skins for j in s["joints"]}
    if not skins:                                      # a toy of rigid parts: what the parts hang from are its joints
        used = {parent[i] for i, n in enumerate(nodes) if "mesh" in n and i in parent}
        lines = [[i] for i in used]
        for line in lines:
            while line[-1] in parent:
                line.append(parent[line[-1]])
        used |= {i for i, n in enumerate(nodes) if sum(any(c in line for line in lines) for c in n.get("children", ())) > 1}      # and where they branch
        if len(used) < 2:
            raise ValueError("this file has no jointed character in it")
    order, seen = [], set()

    def visit(i):                                      # parents before children, only what is a joint
        up = parent.get(i)
        while up is not None and up not in used:
            up = parent.get(up)
        if up is not None and up not in seen:
            visit(up)
        if i not in seen:
            seen.add(i)
            order.append((i, up))

    for j in [j for s in skins for j in s["joints"]] or sorted(used):
        visit(j)
    row = {node: k for k, (node, _) in enumerate(order)}
    names = [nodes[i].get("name", f"joint{i}") for i, _ in order]
    vrm = doc.get("extensions", {}).get("VRMC_vrm", {}).get("humanoid", {}).get("humanBones", {})
    roles = {role: names[row[h["node"]]] for role, h in vrm.items() if h["node"] in row}
    if not roles:
        for bone in names:
            if (role := humanoid_role(bone)) and role not in roles:
                roles[role] = bone
        # a rig that counts Spine, Spine1, Spine2 and one that says chest both land on the same three
    bones = [(names[k], -1 if up is None else row[up], place(i)[:3, 3].copy()) for k, (i, up) in enumerate(order)]

    meshes, folded = [], None
    for n, node in enumerate(nodes):
        if "mesh" not in node:
            continue
        mesh = doc["meshes"][node["mesh"]]
        if "skin" in node:
            skin = doc["skins"][node["skin"]]
            unbind = reader.read(skin["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float) if "inverseBindMatrices" in skin else np.tile(np.eye(4), (len(skin["joints"]), 1, 1))
            bind = np.array([place(j) for j in skin["joints"]]) @ unbind
            lookup = np.array([row[j] for j in skin["joints"]])
            if len(skins) == 1 and len(lookup) == len(order) and np.ptp(bind, axis=0).max() > 1e-4 and np.allclose(np.linalg.det(bind[:, :3, :3]), 1, atol=.01):
                folded = np.empty_like(bind)
                folded[lookup] = bind
        else:                                         # a rigid part: it belongs wholly to the joint above it
            up = n
            while up is not None and up not in used:
                up = parent.get(up)
            if up is None:
                continue
            bind, lookup = np.array([place(n)]), np.array([row[up]])
        primitives, names_of = [], (mesh.get("extras") or {}).get("targetNames")
        wanted = max((len(p.get("targets", ())) for p in mesh["primitives"]), default=0)
        for p in mesh["primitives"]:
            if p.get("mode", 4) != 4:
                continue
            at = p["attributes"]
            xyz = reader.read(at["POSITION"]).astype(float)
            count = len(xyz)
            if "skin" in node:
                joints, weights = reader.read(at["JOINTS_0"]).astype(int), reader.read(at["WEIGHTS_0"]).astype(float)
                extra = 1
                while f"JOINTS_{extra}" in at:         # more than four influences: keep the strongest four
                    joints = np.hstack([joints, reader.read(at[f"JOINTS_{extra}"]).astype(int)])
                    weights = np.hstack([weights, reader.read(at[f"WEIGHTS_{extra}"]).astype(float)])
                    extra += 1
                if joints.shape[1] > 4:
                    keep = np.argsort(-weights, axis=1)[:, :4]
                    joints, weights = np.take_along_axis(joints, keep, 1), np.take_along_axis(weights, keep, 1)
                total = weights.sum(1, keepdims=True)
                joints, weights = np.where(total > 0, joints, 0), np.where(total > 0, weights/np.where(total > 0, total, 1), [1, 0, 0, 0])
            else:
                joints, weights = np.zeros((count, 4), int), np.tile([1., 0, 0, 0], (count, 1))
            blend = np.einsum("vk,vkij->vij", weights, bind[joints])
            faces = reader.read(p["indices"]).reshape(-1, 3).astype(int) if "indices" in p else np.arange(count//3*3).reshape(-1, 3)
            turned = np.einsum("vij,vj->vi", blend[:, :3, :3], xyz)
            if "NORMAL" in at:
                normals = np.einsum("vij,vj->vi", np.linalg.inv(blend[:, :3, :3]).transpose(0, 2, 1), reader.read(at["NORMAL"]).astype(float))
                normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-12)
            else:
                normals = smooth_normals(turned, faces)
            targets = [np.einsum("vij,vj->vi", blend[:, :3, :3], reader.read(t["POSITION"]).astype(float)) if "POSITION" in t else np.zeros((count, 3))
                       for t in p.get("targets", ())]
            targets += [np.zeros((count, 3))]*(wanted-len(targets))
            primitives.append(Primitive(turned+blend[:, :3, 3], normals, faces, lookup[joints], weights, p.get("material", -1),
                                        reader.read(at["TEXCOORD_0"]).astype(float) if "TEXCOORD_0" in at else None, targets))
            primitives[-1].unposed = xyz if "skin" in node else None
            cloth = (doc["materials"][p["material"]].get("extras") or {}).get("fabric") if "material" in p else None
            if cloth:
                primitives[-1].fabric = cloth["profile"]
            if "_FABRIC_HOLD" in at:
                primitives[-1].hold = reader.read(at["_FABRIC_HOLD"]).astype(float).reshape(-1)
        if primitives:
            keys = list(names_of or [f"Key {i+1}" for i in range(wanted)])[:wanted]
            meshes.append(Mesh(node.get("name", mesh.get("name", "Mesh")), primitives, keys, list(node.get("weights", mesh.get("weights", [0.]*wanted)))[:wanted]))

    materials = list(doc.get("materials", ()))
    if any(p.material < 0 for m in meshes for p in m.primitives):
        materials.append({"name": "Default", "pbrMetallicRoughness": {}})
        for m in meshes:
            for p in m.primitives:
                p.material = p.material if p.material >= 0 else len(materials)-1
    images = []
    for image in doc.get("images", ()):
        raw = reader.view(image["bufferView"])[0] if "bufferView" in image else reader.uri(image["uri"])
        images.append((image.get("mimeType") or ("image/png" if raw[:4] == b"\x89PNG" else "image/jpeg"), raw))

    clips = []
    for animation in doc.get("animations", ()):
        tracks = {}
        for channel in animation["channels"]:
            sampler, target = animation["samplers"][channel["sampler"]], channel["target"]
            if target.get("node") not in row or target["path"] not in ("rotation", "translation"):
                continue
            times, values = reader.read(sampler["input"])[:, 0].astype(float), reader.read(sampler["output"]).astype(float)
            how = sampler.get("interpolation", "LINEAR")
            if how == "CUBICSPLINE":                  # its keys, without their tangents
                values = values[1::3]
            tracks[target["node"], target["path"]] = times, values, how == "STEP"
        if not tracks:
            continue
        times = np.unique(np.round(np.concatenate([t for t, _, _ in tracks.values()]), 6))
        rotations = np.tile([0., 0, 0, 1], (len(times), len(order), 1))
        root = np.tile(bones[0][2], (len(times), 1))
        for (node, way), track in tracks.items():
            k = row[node]
            above = place(parent[node]) if node in parent else np.eye(4)
            if way == "rotation":
                frame, rest = _turn_of(above), matrix(nodes[node].get("rotation", (0, 0, 0, 1)))
                rotations[:, k] = [quaternion(frame @ matrix(q) @ rest.T @ frame.T) for q in _sample(track, times, True)]
            elif k == 0:
                root = _sample(track, times, False) @ above[:3, :3].T + above[:3, 3]
        clips.append(Clip(animation.get("name", f"Clip {len(clips)+1}"), times, rotations, root))

    extras = {}
    for holder in [*doc.get("scenes", ()), *nodes]:
        text = (holder.get("extras") or {}).get("creature")
        if isinstance(text, str):
            extras = json.loads(text)
            break
    return Character(bones, meshes, materials, images, list(doc.get("textures", ())), list(doc.get("samplers", ())), clips, extras, roles, folded)


def _sample(track, times, turning):
    when, values, stepped = track
    after = np.clip(np.searchsorted(when, times, side="right"), 1, max(len(when)-1, 1))
    if len(when) == 1:
        return np.repeat(values, len(times), 0)
    before = after-1
    share = np.clip((times-when[before])/np.maximum(when[after]-when[before], 1e-12), 0, 1)[:, None]
    if stepped:
        share = np.floor(share)
    a, b = values[before], values[after]
    if turning:
        dot = np.sum(a*b, 1, keepdims=True)
        b = np.where(dot < 0, -b, b)
        angle = np.arccos(np.clip(np.abs(dot), 0, 1))
        sine = np.where(angle > 1e-5, np.sin(angle), 1)
        out = np.where(angle > 1e-5, np.sin((1-share)*angle)/sine*a + np.sin(share*angle)/sine*b, (1-share)*a + share*b)
        return out/np.linalg.norm(out, axis=1, keepdims=True)
    return (1-share)*a + share*b


def smooth_normals(positions, faces):
    """Area-weighted vertex normals, continuous across vertices that share a place (texture seams)."""
    _, same = np.unique(np.round(positions, 6), axis=0, return_inverse=True)
    same = same.reshape(-1)
    a, b, c = (positions[faces[:, i]] for i in range(3))
    each = np.cross(b-a, c-a)
    total = np.zeros((same.max()+1, 3))
    for i in range(3):
        np.add.at(total, same[faces[:, i]], each)
    out = total[same]
    length = np.linalg.norm(out, axis=1, keepdims=True)
    return np.where(length > 1e-14, out/np.maximum(length, 1e-14), [0., 1., 0.])


def pose_matrices(character, rotations, root):
    """Each bone's world rotation and position for one key of a clip."""
    turns, places = [], []
    for i, (_, parent, at) in enumerate(character.bones):
        local = matrix(rotations[i])
        if parent < 0:
            turns.append(local)
            places.append(np.asarray(root, float))
        else:
            turns.append(turns[parent] @ local)
            places.append(places[parent] + turns[parent] @ (np.asarray(at)-character.bones[parent][2]))
    return np.array(turns), np.array(places)


def skinned(character, primitive, turns, places, target_weights=()):
    """A primitive's vertices and normals in a pose."""
    xyz = primitive.positions + sum((w*t for w, t in zip(target_weights, primitive.targets) if w), 0.)
    rest = np.array([at for _, _, at in character.bones])
    shift = places - np.einsum("bij,bj->bi", turns, rest)
    blend = np.einsum("vk,vkij->vij", primitive.weights, turns[primitive.joints])
    return (np.einsum("vij,vj->vi", blend, xyz) + np.einsum("vk,vki->vi", primitive.weights, shift[primitive.joints]),
            np.einsum("vij,vj->vi", blend, primitive.normals))
