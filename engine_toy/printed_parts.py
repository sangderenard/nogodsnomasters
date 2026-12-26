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
        return _extrusion_tape((strokes for _ in range(layers)),rise,self.height,bead)


def _extrusion_tape(layers, rise, height, bead):
    tape = kp.Tape(("x","z","lift"),(0.,0.,0.))
    volume = 0.
    for layer,strokes in enumerate(layers):
        tape.move({"lift":(layer+1)*rise},.04,.45)
        paths = strokes if layer%2 == 0 else ((b,a) for a,b in reversed(strokes))
        for (x,z),(u,v) in paths:
            tape.move({"x":x,"z":z},.075,.65)
            tape.set_tool(mode=chips.PRINT_EXTRUDE,power=.72)
            tape.move({"x":u,"z":v},.055,.55)
            tape.set_tool(mode=kp.TOOL_OFF,power=0.)
            volume += hypot(u-x,v-z)*bead*rise
    tape.move({"lift":height+.002},.04,.45)
    tape.move({"x":0.,"z":0.},.075,.65)
    tape.event(chips.PRINT_FINISHED)
    return tape.pack(),ceil(1e9*volume)


def prepare_mesh(points):
    """Slice solid Y-up triangles into the printer's existing Kpath recipe."""
    import numpy as np

    triangle = np.array(points,dtype=np.float64,copy=True).reshape(-1,3,3)
    if not len(triangle) or len(triangle)>100000 or not np.isfinite(triangle).all():
        raise ValueError("The printer needs a finite mesh with at most 100000 triangles")
    low,high = triangle.min(axis=(0,1)),triangle.max(axis=(0,1))
    width,height,depth = high-low
    bed_width,bed_depth,bed_height = chips.PRINT_VOLUME_M
    if not (0 < width <= bed_width and 0 < depth <= bed_depth and 0 < height <= bed_height-.002):
        raise ValueError("The mesh is flat or exceeds the printer's build volume")
    triangle -= [(low[0]+high[0])*.5,low[1],(low[2]+high[2])*.5]
    bead = .00048
    count = ceil(height/.0004)
    rows = ceil(depth/bead)
    rise = height/count
    low_y,high_y = triangle[:,:,1].min(axis=1),triangle[:,:,1].max(axis=1)
    commands = 0

    def layers():
        nonlocal commands
        for layer in range(count):
            y = np.nextafter((layer+.5)*rise,np.inf)
            active = triangle[(low_y <= y)&(y < high_y)]
            segments = []
            for face in active:
                limits = [a+(b-a)*((y-a[1])/(b[1]-a[1]))
                          for a,b in zip(face,np.roll(face,-1,axis=0),strict=True)
                          if (a[1] <= y < b[1]) or (b[1] <= y < a[1])]
                if len(limits) != 2:
                    raise ValueError("The mesh has an invalid triangle slice")
                segments.append((limits[0][[0,2]],limits[1][[0,2]]))
            if not segments:
                yield []
                continue
            data = np.asarray(segments)
            x,z = data[:,0].T
            u,v = data[:,1].T
            slopes = np.divide(u-x,v-z,out=np.zeros_like(x),where=v!=z)
            strokes = []
            for row in range(rows):
                line = -depth*.5+(row+.5)*depth/rows
                cuts = np.sort((x+(line-z)*slopes)[((z<=line)&(line<v))|((v<=line)&(line<z))])
                if len(cuts)%2:
                    raise ValueError("The printer needs a closed solid mesh")
                strokes.extend(((a+bead*.5,line),(b-bead*.5,line))
                               for a,b in zip(cuts[::2],cuts[1::2],strict=True) if b-a>bead)
            commands += len(strokes)
            if commands > 10000:
                raise ValueError("This mesh needs more extrusion commands than the printer's job memory")
            yield strokes

    tape,cost = _extrusion_tape(layers(),rise,height,bead)
    if not cost or tape.nbytes > chips.TAPE.stride*8:
        raise ValueError("The mesh contains no printable strokes or exceeds the job memory")
    normals = np.cross(triangle[:,1]-triangle[:,0],triangle[:,2]-triangle[:,0])
    length = np.linalg.norm(normals,axis=1)
    normals = np.divide(normals,length[:,None],out=np.zeros_like(normals),where=length[:,None]!=0.)
    vertices = np.column_stack((triangle.reshape(-1,3),np.repeat(normals,3,axis=0))).astype("<f4")
    return tape,cost,vertices


class PrintLibrary:
    """Geometry already on the machine library and on the Fabricator's disk."""
    def __init__(self, drive, game):
        from pathlib import Path

        self.game = Path(game)
        self.drive = Path(drive)/"workbench"
        index = self.game/"printer-catalogue.json"
        self.catalogue = json.loads(index.read_bytes()) if index.is_file() else []
        self.sources = {"disk":self.drive/"print-files","notebooks":self.drive/"design-notebooks"}
        for folder in self.sources.values():
            folder.mkdir(parents=True,exist_ok=True)

    def entries(self, source, query):
        if source == "machines":
            matches = ((str(key),row[0]) for key,row in enumerate(self.catalogue))
        elif source in self.sources:
            matches = ((file.name,file.name) for file in sorted(self.sources[source].iterdir())
                       if file.is_file() and file.suffix.lower() in {".obj",".stl"})
        else:
            raise ValueError("Choose Machines, Disk or Design Notebooks")
        return [(key,name) for key,name in matches if query.casefold() in name.casefold()]

    def load(self, source, key):
        import numpy as np

        if source == "machines" and key.isascii() and key.isdecimal() and 0 <= int(key) < len(self.catalogue):
            label,first,count,axes = self.catalogue[int(key)]
            packed = np.memmap(self.game/"geometry.f32",mode="r",dtype="<f4",shape=(count,6),offset=first*24)
            return label.rsplit("/",1)[-1],packed[:,:3] @ np.asarray(axes,dtype=float)
        if source not in self.sources or key not in dict(self.entries(source,"")):
            raise ValueError("The selected mesh is unavailable on this source")
        file = self.sources[source]/key
        if file.stat().st_size > 12*1024*1024:
            raise ValueError("The selected mesh exceeds the drive's print input")
        if file.suffix.lower() == ".obj":
            from camera_designer.obj_loader import load_obj

            lines = [line.split() for line in file.read_text(encoding="utf-8").splitlines()]
            raw = np.asarray([[float(v) for v in row[1:4]] for row in lines if row and row[0] == "v"])
            if not len(raw):
                raise ValueError("OBJ mesh has no vertices")
            radius = np.linalg.norm(raw-(raw.min(axis=0)+raw.max(axis=0))*.5,axis=1).max()
            positions,*_ = load_obj("\n".join(" ".join(row) for row in lines
                                             if row and row[0] in {"v","f"}))
            return file.stem,np.asarray(positions).reshape(-1,3)*radius  # OBJ positions are Y-up metres.
        data = file.read_bytes()
        if len(data) >= 84 and len(data) == 84+50*int.from_bytes(data[80:84],"little"):
            records = np.frombuffer(data,offset=84,dtype=np.dtype([("normal","<f4",3),("xyz","<f4",(3,3)),("tags","<u2")]))
            positions = records["xyz"].reshape(-1,3)
        else:
            positions = np.array([[float(v) for v in line.split()[1:]] for line in data.decode("ascii").splitlines()
                                  if line.lstrip().startswith("vertex ")])
        if positions.ndim != 2 or positions.shape[1] != 3 or not len(positions) or len(positions)%3:
            raise ValueError("STL file does not contain complete triangles")
        return file.stem,positions[:,[0,2,1]]*np.array([.001,.001,-.001])  # STL is Z-up millimetres.

    def preview(self, source, key):
        import numpy as np
        from PIL import Image, ImageDraw

        _,vertices = self.load(source,key)
        view = vertices @ np.array([[.86,-.24],[0.,-.94],[-.50,-.41]])
        low,high = view.min(axis=0),view.max(axis=0)
        scale = min(21/max(high[0]-low[0],1e-12),10/max(high[1]-low[1],1e-12))
        screen = (view-(low+high)*.5)*scale+[11,5.5]
        image = Image.new("1",(23,12))
        draw = ImageDraw.Draw(image)
        for triangle in screen.reshape(-1,3,2):
            draw.polygon([tuple(point) for point in triangle],fill=1)
        return "\n".join("".join("#" if image.getpixel((x,y)) else "." for x in range(image.width))
                         for y in range(image.height))

    def prepare(self, source, key):
        import numpy as np
        from inventory_preview import write_image_mesh

        label,points = self.load(source,key)
        tape,cost,vertices = prepare_mesh(points)
        payload = vertices.tobytes()
        revision = sha256(payload).hexdigest()
        folder = self.drive/"print-orders"/revision
        folder.mkdir(parents=True,exist_ok=True)
        (folder/"motion.f64").write_bytes(np.asarray(tape,dtype="<f8").tobytes())
        (folder/"mesh.f32").write_bytes(payload)
        write_image_mesh([(vertices[:,:3],np.eye(3),np.zeros(3),"polypropylene-black")],
                     self.drive/"inventory"/(revision+".pim"))
        return revision,len(vertices),cost,kp.duration(tape),label


def save_panel_notebook_meshes(drive, order, plan, machine):
    """Publish the panel sketchbook's solved contours to the printer's notebook source."""
    import numpy as np
    from pathlib import Path

    folder = Path(drive)/"workbench"/"design-notebooks"
    folder.mkdir(parents=True,exist_ok=True)
    for line in plan.splitlines():
        face,revision,*_ = line.split()
        mesh = np.fromfile(order/"sheet"/(revision+".f32"),dtype="<f4").reshape(-1,6)[:,:3]
        axis = int(np.argmin(mesh.max(axis=0)-mesh.min(axis=0)))
        # Rotate the sheet's thin axis to the printer bed normal and keep winding.
        vertices = mesh[:,[(axis-1)%3,axis,(axis+1)%3]]
        destination = folder/f"{machine}-{face}-{revision[:12]}.obj"
        temp = destination.with_suffix(".pending")
        with temp.open("w",encoding="ascii") as output:
            np.savetxt(output,vertices,fmt="v %.9g %.9g %.9g")
            np.savetxt(output,np.arange(1,1+len(vertices)).reshape(-1,3),fmt="f %d %d %d")
        temp.replace(destination)


PARTS = {
    "knob": PrintedPart("knob","Printed D-shaft knob",KNOB_HEIGHT,
                        _circle(0.,0.,KNOB_RADIUS),(_knob_bore(),)),
    "bracket": PrintedPart("bracket","Printed corner bracket",.005,
                           ((-.018,-.012),(.018,-.012),(.018,-.003),(-.005,.012),(-.018,.012)),
                           (_circle(-.011,.005,.0017),_circle(.011,-.007,.0017))),
    "board-bracket": PrintedPart("board-bracket","PCB foot with case tab",.006,
                                 ((-.010,-.007),(.014,-.007),(.014,.007),(-.010,.007)),
                                 (_circle(-.004,0.,.0016),_circle(.008,0.,.0011))),
    "fan-bracket": PrintedPart("fan-bracket","Inline fan strap adapter",.005,
                               ((-.039,-.010),(.039,-.010),(.039,.010),(-.039,.010)),
                               (_circle(-.030,0.,.0016),_circle(.030,0.,.0016),
                                _circle(-.019,0.,.0011),_circle(.019,0.,.0011))),
}

# PCB and fan hardware are serviceable separately. The case seats on the
# bracket tabs with the same flush M2 joint at each fastening point.
CASE_BRACKET_SCREW = dict(thread="M2", head="flat", drive="hex-socket", shank_m=.005,
                          attributes={"service_removable": False})

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

for _key, _part in PARTS.items():
    # the version is the design's own revision: the geometry the printer fills
    manufacture.declare(f"printed/{_key}", make="Studio", model=f"printed-{_key}", version=_part.revision[:8],
                        lot="polypropylene-spool-1", batch="0", made_by=manufacture.FABRICATOR["printer"],
                        revision=_part.revision)
    # the print takes the time of the tape the printer runs (its own kpath) and draws the part's volume of filament, in mm^3,
    # from the spool lot (the extrusion tape's own measure of what it laid)
    _tape, _volume_mm3 = _part.prepare()
    manufacture.declare_recipe("printer", f"printed/{_key}", seconds=kp.duration(_tape), cost_lane="polypropylene-spool-1")
