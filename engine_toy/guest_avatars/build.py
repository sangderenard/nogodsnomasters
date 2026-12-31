"""Export the woodland guest models as articulated glTF assets."""
import argparse
import json
import math
import struct
from pathlib import Path

# Species, primary fur, muzzle, markings, cloth, ear shape, tail shape, field gear.
ROSTER = {
    "raccoon": ("Raccoon", "827F8A", "E5D9BE", "393341", "4F8B70", "round", "rings", "hat"),
    "red-fox": ("Red fox", "DC723D", "FFF1CB", "4C3538", "398384", "point", "brush", "scarf"),
    "badger": ("Badger", "777784", "EEE8DF", "34313B", "DAA347", "round", "stub", "satchel"),
    "river-otter": ("River otter", "966046", "F0CA95", "533B37", "479CB6", "small", "swim", "kerchief"),
    "squirrel": ("Squirrel", "AC734F", "FFE2AE", "613C3C", "6C71A4", "point", "curl", "vest"),
    "hare": ("Hare", "BC9277", "F7DDC1", "845C52", "B55A78", "long", "stub", "scarf"),
    "black-bear": ("Black bear", "595154", "CF9C6E", "352D33", "BF6D44", "round", "stub", "pack"),
    "skunk": ("Skunk", "474250", "ECE3D8", "282535", "9479AE", "small", "plume", "kerchief"),
}
MEMBER = ("Member", "547674", "B87D62", "4B3D43", "CD955D", "small", "stub", "member")


def rotation(axis, angle):
    xyz = [0., 0., 0.]
    xyz[axis] = math.sin(angle / 2)
    return [*xyz, math.cos(angle / 2)]


def surface(size, taper, rings=9, sides=14):
    """A closed, indexed ellipsoid with an optional taper for long ears."""
    x, y, z = size
    points = [(0., -y, 0.)]
    normals = [(0., -1., 0.)]
    for ring in range(1, rings):
        latitude = math.pi * (ring / rings - .5)
        height, circle = math.sin(latitude), math.cos(latitude)
        width = circle * (1. - taper * height)
        for wedge in range(sides):
            angle = math.tau * wedge / sides
            a, b = math.cos(angle), math.sin(angle)
            points.append((x * width * a, y * height, z * width * b))
            slope = height * (1. - taper * height) + taper * (1. - height**2)
            normal = (circle*a/x, slope/y, circle*b/z)
            magnitude = math.hypot(*normal)
            normals.append(tuple(value / magnitude for value in normal))
    top = len(points)
    points.append((0., y, 0.))
    normals.append((0., 1., 0.))
    indices = []
    for a in range(sides):
        b = (a + 1) % sides
        indices.extend((0, 1+a, 1+b))
        for ring in range(rings-2):
            lower = 1 + ring*sides
            upper = lower + sides
            indices.extend((lower+a, upper+a, lower+b, lower+b, upper+a, upper+b))
        indices.extend((top, top-sides+b, top-sides+a))
    return points, normals, indices


class Model:
    def __init__(self, key):
        self.gltf = {
            "asset": {"version": "2.0", "generator": "SpeakToMe woodland guests"},
            "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [], "meshes": [],
            "materials": [], "bufferViews": [], "accessors": [],
            "extras": {"id": key, "up": "+Y", "front": "+Z", "floor": 0},
        }
        self.binary = bytearray()
        self.colors = {}
        self.root = self.node(None, "Root", (0, 0, 0))

    def node(self, parent, name, xyz, turn=None):
        nodes = self.gltf["nodes"]
        index = len(nodes)
        entry = {"name": name, "translation": xyz}
        if turn is not None:
            entry["rotation"] = rotation(*turn)
        nodes.append(entry)
        if parent is not None:
            nodes[parent].setdefault("children", []).append(index)
        return index

    def accessor(self, values, kind, component, bounds=False):
        flat = values if kind == "SCALAR" else [v for row in values for v in row]
        binary = self.binary
        binary.extend(bytes(-len(binary) % 4))
        offset = len(binary)
        binary.extend(struct.pack(f"<{len(flat)}{'f' if component == 5126 else 'H'}", *flat))
        views = self.gltf["bufferViews"]
        accessors = self.gltf["accessors"]
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(binary)-offset})
        entry = {"bufferView": len(views)-1, "componentType": component, "count": len(values), "type": kind}
        if bounds:
            columns = list(zip(*values)) if kind != "SCALAR" else [values]
            entry.update(min=[min(col) for col in columns], max=[max(col) for col in columns])
        accessors.append(entry)
        return len(accessors)-1

    def part(self, parent, name, xyz, size, color, *, turn=None, taper=0.):
        if color not in self.colors:
            materials = self.gltf["materials"]
            self.colors[color] = len(materials)
            rgb = (int(color[i:i+2], 16) / 255 for i in (0, 2, 4))
            linear = [v/12.92 if v < .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
            materials.append({"name": color, "pbrMetallicRoughness": {
                "baseColorFactor": linear + [1.], "metallicFactor": 0., "roughnessFactor": .86}})
        verts, normals, indices = surface(size, taper)
        meshes = self.gltf["meshes"]
        index = self.node(parent, name, xyz, turn)
        self.gltf["nodes"][index]["mesh"] = len(meshes)
        meshes.append({"name": name, "primitives": [{
            "attributes": {"POSITION": self.accessor(verts, "VEC3", 5126, True),
                           "NORMAL": self.accessor(normals, "VEC3", 5126)},
            "material": self.colors[color],
            "indices": self.accessor(indices, "SCALAR", 5123),
        }]})

    def animate(self, name, times, tracks):
        timing = self.accessor(times, "SCALAR", 5126, True)
        channels, samplers = [], []
        for node, axis, angles in tracks:
            channels.append({"sampler": len(samplers), "target": {"node": node, "path": "rotation"}})
            output = self.accessor([rotation(axis, angle) for angle in angles], "VEC4", 5126)
            samplers.append({"input": timing, "output": output})
        self.gltf.setdefault("animations", []).append({"name": name, "channels": channels, "samplers": samplers})

    def write(self, path):
        binary = self.binary
        binary.extend(bytes(-len(binary) % 4))
        self.gltf["buffers"] = [{"byteLength": len(binary)}]
        header = json.dumps(self.gltf, separators=(",", ":")).encode()
        header += b" " * (-len(header) % 4)
        total = 28 + len(header) + len(binary)
        path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, total, len(header), b"JSON")
                         + header + struct.pack("<I4s", len(binary), b"BIN" + bytes(1)) + binary)


def tails(part, joint, shape, fur, cream, dark):
    if shape == "rings":
        for i in range(7):
            radius = .128 - i*.011
            part(joint, f"Tail ring {i+1}", (.041*i, .019*i, -.056*i),
                 (radius, radius, .09), dark if i%2 == 0 else fur, turn=(1, -.45))
    if shape == "brush":
        part(joint, "Brush", (.18, .065, -.18), (.126, .130, .278), fur, turn=(1, -.66))
        part(joint, "Brush tip", (.31, .075, -.355), (.095, .088, .124), cream, turn=(1, -.66))
    if shape == "swim":
        part(joint, "Swimming tail", (.143, -.139, -.195), (.106, .071, .277), fur, turn=(1, -.53))
    if shape == "stub":
        part(joint, "Tail puff", (0, 0, -.093), (.102, .101, .115), fur)
    if shape in ("curl", "plume"):
        part(joint, "Tail bend", (.061, .121, -.198), (.158, .201, .166), fur, turn=(0, .65))
        part(joint, "Tall tail", (.206, .329, -.261), (.198, .352, .154), fur, turn=(2, -.34))
        if shape == "curl":
            part(joint, "Tail accent", (.235, .39, -.372), (.11, .217, .048), dark, turn=(2, -.34))
        else:
            for offset in (-.061, .061):
                part(joint, "White tail stripe", (.221+offset, .366, -.389),
                     (.047, .262, .044), cream, turn=(2, -.34))


def gear(part, style, torso, head, base, accent):
    brass = "E7BC70"
    if style == "hat":
        part(head, "Field hat brim", (.03, .283, -.007), (.315, .035, .241), accent, turn=(2, -.13))
        part(head, "Felt crown", (.019, .362, -.023), (.208, .113, .158), accent, turn=(2, -.13))
        part(head, "Hat band", (.021, .321, -.02), (.212, .032, .164), "39574B", turn=(2, -.13))
        part(head, "Brass hat pin", (.09, .326, .137), (.026, .026, .012), brass)
    if style in ("scarf", "kerchief"):
        part(torso, "Neck wrap", (0, .393, .021), (base*.92, .073, .164), accent)
        part(torso, "Knot", (.10, .364, .159), (.057, .055, .046), accent)
        part(torso, "Scarf end", (.142, .277, .163), (.054, .102, .02), accent, turn=(2, .39))
        part(torso, "Scarf trim", (.171, .211, .179), (.031, .009, .009), brass, turn=(2, .39))
    if style == "vest":
        for side in (-1, 1):
            part(torso, "Vest panel", (side*.123, .222, .093), (.094, .215, .092), accent, turn=(2, -.17*side))
            part(torso, "Pocket stitch", (side*.125, .151, .182), (.046, .010, .009), brass)
    if style in ("pack", "satchel"):
        x, y, z = (0., .17, -.184) if style == "pack" else (.187, .096, .133)
        part(torso, "Canvas bag", (x,y,z), (.139, .153, .097), accent)
        part(torso, "Flap", (x,y+.063,z+(.076 if style == "satchel" else -.076)),
             (.126, .071, .044), "926843")
        if style == "satchel":
            part(torso, "Crossbody strap", (-.028, .25, .157), (.026, .218, .029), "835A49", turn=(2, .53))
            part(torso, "Clasp", (x,y+.032,z+.115), (.025, .025, .01), brass)
        else:
            for side in (-1, 1):
                part(torso, "Shoulder strap", (side*.139, .252, .143), (.027, .145, .042), accent)


def member_details(part, torso, head, skin, accent):
    part(head, "Hair", (0,.185,-.035), (.265,.177,.190), "493735")
    part(head, "Side-swept fringe", (-.065,.229,.119), (.186,.081,.083), "493735", turn=(2,.20))
    part(head, "Nose", (0,.041,.209), (.030,.029,.028), skin)
    for side in (-1, 1):
        part(head, "Ear", (side*.249,.063,-.008), (.044,.064,.054), skin)
        part(torso, "Jacket facing", (side*.057,.230,.132), (.035,.188,.032), "75918A", turn=(2,-side*.14))
    part(head, "Collar facing", (0,-.142,.065), (.126,.036,.091), "E5C7A5")
    part(torso, "Canvas patch", (.147,.245,.144), (.042,.043,.016), accent)
    part(torso, "Jacket pocket", (-.132,.144,.156), (.061,.040,.018), "3B5958")
    for height in (.115,.181,.245):
        part(torso, "Brass button", (0,height,.174), (.011,.011,.009), "DBB881")


def make(key):
    member = key == "member"
    _, fur, cream, dark, accent, ears, tail, style = MEMBER if member else ROSTER[key]
    breadth, loft = {"badger": (1.13, -.055), "black-bear": (1.17, .045),
                     "river-otter": (.89, -.055), "hare": (.89, .02),
                     "squirrel": (.92, -.03)}.get(key, (1., 0.))
    model = Model(key)
    part, node = model.part, model.node
    pelvis = node(model.root, "Hips", (0., .41, 0.))
    torso = node(pelvis, "Chest", (0., .12+loft, .015))
    head = node(torso, "Head", (0., .511, .025))
    joint = None if member else node(pelvis, "Tail", (0., .06, -.152))
    base = .25*breadth
    part(torso, "Soft coat", (0,.147,0), (base,.319,.173), fur, taper=.12)
    part(torso, "Shirt" if member else "Belly", (0,.144,.125), (.157*breadth,.22,.074),
         "CEBA9C" if member else cream)
    h = .282*breadth
    part(head, "Face", (0,.074,0), (h,.249,.209), cream if member else fur)
    muzzle = .186 + (.022 if key in ("red-fox", "river-otter") else 0.)
    if member:
        member_details(part, torso, head, cream, accent)
        part(head, "Smile", (0,-.023,.198), (.045,.009,.009), "754B44")
    else:
        part(head, "Muzzle", (0,0,muzzle), (.125*breadth,.083,.090), cream)
        part(head, "Nose", (0,.031,muzzle+.077), (.046,.028,.026), "30252D")
        part(head, "Nose shine", (-.013,.043,muzzle+.099), (.012,.007,.005), "A7837E")
        part(head, "Mouth", (0,-.044,muzzle+.068), (.034,.007,.008), dark)
    if key in ("badger", "skunk", "squirrel"):
        part(head, "Forehead stripe", (0,.193,.126),
             (.058 if key != "squirrel" else .025,.13,.067), cream)
    if key == "badger":
        part(head, "White nose bridge", (0,.107,.201), (.046,.115,.034), cream)
    if key == "skunk":
        part(head, "White crown", (0,.29,-.002), (.064,.043,.134), cream)
        for side in (-1, 1):
            part(torso, "White back stripe", (side*.073,.181,-.148), (.054,.233,.033), cream)

    arms, knees, legs, ear_joints = [], [], [], []
    for side, label in ((-1,"L"), (1,"R")):
        eye = side*.097*breadth
        if key in ("raccoon", "badger"):
            part(head, "Eye mask "+label, (eye+side*.016,.102,.17),
                 (.101,.079 if key == "raccoon" else .122,.042), dark, turn=(2,-.24*side))
        if key in ("red-fox", "skunk"):
            part(head, "Cheek ruff "+label, (side*.146,.013,.127), (.119,.069,.082), cream, turn=(2,.33*side))
        sclera = "FFF1DB" if member or key in ("raccoon", "badger", "skunk") else "503537"
        part(head, "Eye "+label, (eye,.118,.205), (.039,.046,.025), sclera)
        part(head, "Pupil "+label, (eye+.004*side,.115,.23), (.021,.031,.011), "251D27")
        part(head, "Catchlight "+label, (eye-.007,.128,.24), (.009,.011,.004), "FFF9E9")
        if key in ("hare", "squirrel"):
            part(head, "Incisor "+label, (side*.014,-.057,muzzle+.067), (.013,.021,.015), "FFF5E4")
        if key in ("river-otter", "hare"):
            for i in range(3):
                part(head, f"Whisker spot {label}{i}",
                     (side*(.052+.016*i),-.008-.012*(i%2),muzzle+.078-.009*i), (.006,.006,.005), dark)
        width, length, tilt, taper = {
            "round": (.088,.097,.32,.05), "small": (.068,.071,.37,.09),
            "point": (.087,.15,.27,.65), "long": (.074,.25,.18,.18),
        }[ears]
        if not member:
            ear = node(head, "Ear."+label, (side*h*.68,.233,-.017))
            ear_joints.append(ear)
            part(ear, "Outer ear "+label, (side*length*.21,length*.63,0), (width,length,.061),
                 fur, turn=(2,-tilt*side), taper=taper)
            part(ear, "Inner ear "+label, (side*length*.22,length*.68,.044), (width*.60,length*.71,.028),
                 "D8A18C" if key != "skunk" else "AA879F", turn=(2,-tilt*side), taper=taper)
        shoulder = node(torso, "Shoulder."+label, (side*(base-.014),.283,0))
        elbow = node(shoulder, "Elbow."+label, (side*.069,-.169,.008))
        paw = node(elbow, "Paw."+label, (side*.036,-.15,.019))
        arms.append(shoulder)
        part(shoulder, "Upper arm "+label, (side*.036,-.083,0), (.073,.126,.073), fur, turn=(2,.31*side))
        part(elbow, "Forearm "+label, (side*.020,-.073,.006), (.063,.115,.066), fur, turn=(2,.24*side))
        part(paw, "Hand "+label, (0,-.01,.012), (.072,.066,.067),
             cream if member else dark if key in ("red-fox","skunk") else fur)
        hip = node(pelvis, "Hip."+label, (side*base*.49,-.017,0))
        knee = node(hip, "Knee."+label, (0,-.166,.013))
        ankle = node(knee, "Ankle."+label, (0,-.169,.005))
        legs.append(hip)
        knees.append(knee)
        leg_color = "6D6260" if member else fur
        part(hip, "Thigh "+label, (0,-.077,0), (.101*breadth,.131,.105), leg_color)
        part(knee, "Shin "+label, (0,-.072,0), (.076,.111,.083), leg_color)
        part(ankle, "Foot "+label, (0,.008,.062), (.096,.066,.142 if ears == "long" else .115),
             dark if member or key in ("red-fox","badger","skunk") else fur)

    idle = [(head,2,[0.,.07,0.,-.07,0.])]
    if not member:
        tails(part, joint, tail, cream if key == "hare" else fur, cream, dark)
        gear(part, style, torso, head, base, accent)
        idle.extend([(joint,1,[0.,-.12,0.,.12,0.]), (ear_joints[0],2,[0.,.1,0.,-.02,0.])])
    model.animate("Idle", [0.,.9,1.8,2.7,3.6], idle)
    gait = [0.,.36,0.,-.36,0.]
    model.animate("Walk", [0.,.22,.44,.66,.88], [
        (legs[0],0,gait), (legs[1],0,[-x for x in gait]),
        (knees[0],0,[0.,.40,0.,.09,0.]), (knees[1],0,[0.,.09,0.,.40,0.]),
        (arms[0],0,[-x*.65 for x in gait]), (arms[1],0,[x*.65 for x in gait]),
    ])
    model.animate("Wave", [0.,.35,.55,.77,.99,1.2,1.55], [
        (arms[1],2,[0.,2.28,2.51,2.23,2.51,2.28,0.]),
        (head,2,[0.,-.08,-.08,-.08,-.08,-.08,0.]),
    ])
    return model


def main(directory, member_only=False):
    directory.mkdir(parents=True, exist_ok=True)
    if member_only:
        make("member").write(directory / "member.glb")
        return
    entries = []
    for key, (name, *_) in ROSTER.items():
        asset = key + ".glb"
        make(key).write(directory / asset)
        entries.append({"id": key, "name": name, "asset": asset, "clips": ["Idle", "Walk", "Wave"]})
    (directory / "roster.json").write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--member", action="store_true", help="export the member body only")
    args = parser.parse_args()
    main(args.directory, args.member)
