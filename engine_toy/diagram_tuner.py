"""Local light-table tuner. One live diagram, one native tracer, no background recording."""
import base64
from dataclasses import replace
import hashlib
import json
import math
from pathlib import Path
import threading
import time
import numpy as np

import dark_photo_server as server
from camera_designer.beam_diagram import DIAGRAM_SIDES
from camera_designer.light_bake import LightBake
from camera_designer.light_bake_picture import drawn,exposures,glass_triangles
from camera_designer.light_window import LightWindow, LiveLight, jpeg
from drone_phase_photo import setup,WHEEL_HEAD,UM
from drone_reducer import Reducer,GREEN,pupil
from diagram_fit import TRAVEL_UM
from drone_relief import Relief,COUNT,STOCK_NM
from drone_coatings import index as film_index
from drone_range_focus import DISTANCES

FIELDS = {
    "telemetry": ([0,0,0],100000),
    "telemetry_fold": ([0,10000,0],290000),
    "fixed": ([-13000,0,0],244000),
    "fixed_train": ([21000,9900,0],141000),
    "train": ([-9000,0,0],19200),
    "head": ([0,0,-600],9600),
    "stop": ([-1900,0,0],1600),
    "rim": ([-(WHEEL_HEAD.input_at-WHEEL_HEAD.foil/2)/UM,0,0],240),
    "wheel": ([-47675,-10850,0],115200),
    "crown": ([0,0,0],34000),
    "projector": ([-2400,0,0],43500),
    "facet": ([0,0,0],7600),
    "forward": ([8300,0,0],20500),
    "scanner": ([22100,0,4000],19200),
}
FIXED_FIELDS = {"fixed","fixed_train"}
TELEMETRY_FIELDS = {"telemetry","telemetry_fold"}
ASSEMBLY_FIELDS = {*TELEMETRY_FIELDS,"crown","projector","facet","forward","scanner",*FIXED_FIELDS}
DRIVE_ORDER = ("laser-red","laser-green","laser-blue","laser-nir","laser-uv")
DEFAULT = dict(trim_deg=[0.,0.,0.,0.],common_um=0.,spacing_um=0.,splitter="bare",focal_mm=12.,drive=None,aim_y=0.,aim_z=0.,vertex=5.,range_mm=17,focus_trim_um=0.,scanner=False,finder=False,wheels=None,protected=False,stereo=True,route=None,index="standard",closed=[],marks="qr",mark_mm=500.,cap="bare",sample="paper",stretch=2.5,fast_deg=0.,slow_deg=0.,exit_mm=4.8,cased=True,field="head",side="top",history=24,light=3.,parts=4.,bore=120,trim=0,bend=[0.,0.,0.,0.],insert=None)
WIDTH = 640


def control_description():
    """The same physical settings are accepted by the desk, presets and saved drawings."""
    from drone_front_index import DETENTS,SHUTTERS
    from drone_mirror_block import TRAVEL
    from drone_mirror_texture import DOF
    return dict(schema="dark-studio-controls-v1",shutters=SHUTTERS,adjustments=DOF,
        axes_deg=DETENTS,slide_mm=dict(both=0.,pickoff=-TRAVEL,through=TRAVEL),
        choices=[
            dict(label="Dual",changes=dict(route="both",closed=[])),
            dict(label="Pickoff only",changes=dict(route="pickoff",closed=[])),
            dict(label="Through only",changes=dict(route="through",closed=[])),
            dict(label="Near / far",changes=dict(index="near_far",route="both",closed=[])),
            dict(label="Far / near",changes=dict(index="far_near",route="both",closed=[])),
            dict(label="Wheels",changes=dict(index="standard")),
            dict(label="Receivers dark",changes=dict(closed=[k for k in SHUTTERS if k not in ("pickoff","through")])),
            dict(label="All closed",changes=dict(closed=list(SHUTTERS)))])


def controlled(current,changes):
    """Apply one partial optical description atomically, never a target percentage."""
    if not isinstance(changes,dict) or not changes:
        raise ValueError("Supply optical changes")
    server._only(changes,("route","index","closed","splitter","cap","sample","wheels","common_um","spacing_um","trim_deg",
        "drive","fast_deg","slow_deg","range_mm","focus_trim_um","marks","mark_mm","exit_mm"),"optical controls")
    row=dict(current,**changes)
    if not (row["field"] in ("projector","forward","scanner") and row["scanner"] and
            row["cased"] and row["wheels"] and row["finder"]):
        raise ValueError("Fit the paired scanner before using its controls")
    return checked(row)


def checked(raw):
    server._only(raw,DEFAULT,"tuner")
    row = {**DEFAULT,**raw}
    if row["drive"] is not None:
        if (row["field"] not in ASSEMBLY_FIELDS or not isinstance(row["drive"],list)
                or len(row["drive"])!=len(DRIVE_ORDER)):
            raise ValueError("Receiver pose requires five emitter drives on the assembly")
        row["drive"] = [server._number(x,"drive",0.,1.) for x in row["drive"]]
    if row["side"] not in tuple(DIAGRAM_SIDES) or row["field"] not in tuple(FIELDS):
        raise ValueError("Choose a known view and field")
    if row["bore"] not in (0,120,140,160) or type(row["bore"]) is not int:
        raise ValueError("Choose an available snoot")
    for key,lo,hi,whole in (("trim",-TRAVEL_UM,TRAVEL_UM,False),("history",1,160,True),
                            ("light",0,30,False),("parts",0,12,False)):
        row[key] = server._number(row[key],key,lo,hi,whole)
    for k,lo,hi in (("aim_y",-300,300),("aim_z",-300,300),("vertex",4,7),("focal_mm",10,18)):
        row[k] = server._number(row[k],k,lo,hi,False)
    row["range_mm"] = server._number(row["range_mm"],"range",17,max(DISTANCES),True)
    if row["range_mm"] not in (17,*DISTANCES) or type(row["cased"]) is not bool:
        raise ValueError("Choose a measured distance and a casing state")
    if type(row["scanner"]) is not bool or (row["scanner"] and row["range_mm"]<35):
        raise ValueError("The steering head needs at least 35 mm of unfolded distance")
    if type(row["finder"]) is not bool or (row["finder"] and (not row["scanner"] or row["range_mm"]<50)):
        raise ValueError("The colour finder needs the steering head and a path of at least 50 mm")
    from studio_witness import SAMPLES
    if row["sample"] not in SAMPLES:
        raise ValueError("Select a known witness")
    row["stretch"]=server._number(row["stretch"],"Stretch",1.5,3.,False)
    from drone_mirror_block import translations
    for axis,limit in (("common_um",500.),("spacing_um",1000.)):
        row[axis]=server._number(row[axis],axis,-limit,limit)
    translations(row["common_um"],row["spacing_um"])
    if isinstance(row["splitter"],dict):
        from drone_mirror_texture import texture
        server._only(row["splitter"],("periods","width_um"),"mirror texture")
        row["splitter"]=texture(row["splitter"].get("periods"),row["splitter"].get("width_um"))
    elif row["splitter"] not in ("bare","ruled"):
        raise ValueError("Choose bare or ruled splitter")
    if row["cap"] not in ("bare","flat","dome"):
        raise ValueError("Select a supported accessory")
    if row["marks"] not in ("qr","dot"):
        raise ValueError("Select QR or dots")
    row["mark_mm"]=server._number(row["mark_mm"],"Mark distance",150.,10000.,False)
    if type(row["stereo"]) is not bool:
        raise ValueError("Choose splitter in or out")
    from drone_front_index import check
    if row["route"] is None:
        row["route"]="both" if row["stereo"] else "through"
    check(row["index"],row["route"],row["closed"])
    row["stereo"]=row["route"]=="both"
    row["closed"]=sorted(row["closed"])
    if type(row["protected"]) is not bool or (row["protected"] and row["wheels"] is None):
        raise ValueError("Mount the accessory ring before the cowl")
    if row["wheels"] is not None:
        from drone_accessory_ring import validate
        row["wheels"] = validate(row["wheels"])
        if not row["finder"]:
            raise ValueError("The ring needs the steering head and RGB finder")
        if row["wheels"][0]=="grating" and (row["sample"]=="balloon" or row["cap"]!="bare" or row["index"]!="standard"):
            raise ValueError("The three-order grating continuation needs a plane witness and no accessory cap")
        if row["cased"] and row["range_mm"]<75:
            raise ValueError("Use at least 75 mm for the integrated mirror block")
    if row["field"]=="scanner" and not row["scanner"]:
        raise ValueError("Fit the steering head for its detail view")
    for key,limit in (("fast_deg",1.),("slow_deg",1.4)):
        row[key] = server._number(row[key],key,-limit,limit)
    from drone_mirror_block import mirror_poses
    if not isinstance(row["trim_deg"],list) or len(row["trim_deg"])!=4:
        raise ValueError("Supply fast and slow trims for both mirrors")
    row["trim_deg"]=[server._number(x,"mirror trim",-2.8,2.8) for x in row["trim_deg"]]
    for pose in mirror_poses((row["fast_deg"],row["slow_deg"]),trim_deg=row["trim_deg"]).values():
        if abs(pose[0])>1. or abs(pose[1])>1.4:
            raise ValueError("Scan plus trim exceeds the gimbal limits")
    row["focus_trim_um"] = server._number(row["focus_trim_um"],"focus trim",-7100,7100)
    if row["exit_mm"] is not None:
        row["exit_mm"] = server._number(row["exit_mm"],"exit diameter",.1,4.8)
    if math.hypot(row["aim_y"],row["aim_z"])>300:
        raise ValueError("Maximum radial slide is 300 µm")
    if float(row["trim"]).is_integer():
        row["trim"] = int(row["trim"])
    if not isinstance(row["bend"],list) or len(row["bend"])!=4:
        raise ValueError("Supply both curvature changes for each singlet")
    row["bend"] = [server._number(x,"curvature change",-1.e5,1.e5) for x in row["bend"]]
    if row["insert"] is not None:
        insert = row["insert"]
        server._only(insert,("heights_nm","form","front","rear","shift_um","serial","witness_nm","figure_nm","clearance_um","alignment"),"insert")
        if row["bore"]!=120:
            raise ValueError("Use the 120 µm snoot with the corrector")
        heights = insert.get("heights_nm",[0.]*COUNT)
        if not isinstance(heights,list) or len(heights)!=COUNT:
            raise ValueError("Use the radial sites from a fitted insert")
        layers = {}
        for side in ("front","rear"):
            if not isinstance(insert.get(side,[]),list):
                raise ValueError("Film order must be an array")
            layers[side] = []
            for layer in insert.get(side,[]):
                if not isinstance(layer,list) or len(layer)!=2:
                    raise ValueError("A film needs its material and thickness in nm")
                name,t = layer
                if not isinstance(name,str):
                    raise ValueError("Use a film name")
                film_index(name,GREEN)
                nm = server._number(t,"film thickness",0,1.e6,False)
                if nm<=0:
                    raise ValueError("A layer needs positive thickness")
                layers[side].append([name,nm])
        shift = insert.get("shift_um",[0.,0.])
        if not isinstance(shift,list) or len(shift)!=2:
            raise ValueError("Supply a Y,Z displacement")
        row["insert"] = dict(form=insert.get("form","smooth"),
            heights_nm=[server._number(x,"height",-STOCK_NM,STOCK_NM,False) for x in heights],
            shift_um=[server._number(v,"shift",-4.,4.,False) for v in shift],serial=str(insert.get("serial","")),**layers)
        part = row["insert"]
        insert_part(part)
        if "witness_nm" in insert:
            witness = insert["witness_nm"]
            if not part["serial"] or not isinstance(witness,list) or len(witness)!=COUNT:
                raise ValueError("A fabricated cartridge needs its original radial drawing")
            part["witness_nm"] = [server._number(x,"witness height",-STOCK_NM,STOCK_NM,False) for x in witness]
            part["figure_nm"] = server._number(insert.get("figure_nm"),"site error",0.,STOCK_NM,False)
            part["clearance_um"] = server._number(insert.get("clearance_um"),"seating radius",0.,2.,False)
            if "alignment" in insert:
                a = insert["alignment"]
                server._only(a,("command","history"),"alignment")
                cmd,hist = a.get("command"),a.get("history")
                if not isinstance(cmd,list) or len(cmd)!=2 or not isinstance(hist,list) or not 1<=len(hist)<=4:
                    raise ValueError("Invalid alignment receipt")
                part["alignment"] = dict(command=[server._number(v,"trim",-2.,2.,False) for v in cmd],
                                         history=[server._number(v,"residual",0.,2.,False) for v in hist])
                # This is the exported measurement log. Restoring the pose uses
                # the independently travel-checked shift, never the command.
    return row


def field_dimensions(s):
    if s["field"] in ("projector","forward") and s["range_mm"]!=17 and s["side"] not in ("left","right"):
        a = -25 if s["field"]=="projector" else -3
        b = s["range_mm"]+3+(s["stretch"]*18 if s["sample"]=="balloon" else 0)
        return [(a+b)*500,0,0],(b-a)*1000
    if s["field"]=="scanner" and s["wheels"] and s["cased"]:
        return [24900,0,0],54000
    return FIELDS[s["field"]]


def field_view(s):
    point,span = field_dimensions(s)
    square = dict(side=s["side"],centre_m=(np.array(point)*UM).tolist(),span_m=span*UM)
    return server.camera(dict(angle="overhead-parts",width=WIDTH,square=square))


def insert_part(d):
    if d is None:
        return None
    return Relief(tuple(d["heights_nm"]),d["form"],tuple(map(tuple,d["front"])),
                  tuple(map(tuple,d["rear"])),tuple(d["shift_um"]),d["serial"])


def optics(s):
    spec = replace(WHEEL_HEAD,snoot_bore_m=s["bore"]*UM)
    lens = Reducer(bend=tuple(s["bend"]),relief=insert_part(s.get("insert")))
    spacing = lens.spacing(GREEN)+s["trim"]*UM
    return spec,lens,spacing


def range_drawing(disk,s):
    from drone_five_projector import Projector
    from drone_range_focus import calibrate
    part = Projector(y_um=s["aim_y"],z_um=s["aim_z"],vertex_mm=s["vertex"],focal_mm=s["focal_mm"])
    if s["range_mm"]==17:
        return part,None
    base,_,_ = fitted_bank(disk,{**s,"range_mm":17,"scanner":False,"finder":False,"wheels":None,"protected":False,"aim_y":0.,"aim_z":0.,"vertex":5.})
    cache = disk/("range-focus.json" if s["focal_mm"]==12. else f"range-focus-{s['focal_mm']}.json")
    data = json.loads(cache.read_text()) if cache.is_file() else None
    if not data or data["source"]!=base.meta["sha256"] or "exit_stops" not in data["settings"][0]:
        if base.rays_traced()<85000:
            base.trace(rays=85000-base.rays_traced(),ray_budget=6144,chunk_bursts=5,gpu=False)
        data = calibrate(base)
        cache.write_text(json.dumps(data,indent=2,allow_nan=False))
    row, = (v for v in data["settings"] if v["distance_mm"]==s["range_mm"])
    setting = round(row["focus_mm"]+s["focus_trim_um"]*.001,9)
    part = replace(part,card_mm=s["range_mm"],focus_mm=setting,exit_mm=s["exit_mm"],cased=s["cased"])
    return part,dict(row,source=data["source"],step_um=data["step_um"],input_flights=data["input_flights"])


def fitted_bank(disk,s):
    from drone_five_focus import setup as bank_setup
    from drone_five_projector import Projector
    from dataclasses import asdict
    base = disk/"crown.lightbake"
    bake = LightBake(base) if (base/"bake.json").exists() else bank_setup(base)
    if bake.meta["notes"].get("source")!="five-focus":
        raise ValueError("Expected a five-arm exposure")
    projector = calibration = None
    if s["field"]!="crown":
        part,calibration = range_drawing(disk,s)
        projector = asdict(part)
        scan_deg = [s["fast_deg"],s["slow_deg"]] if s["scanner"] else None
        drawing = dict(projector,scan_deg=scan_deg) if scan_deg else projector
        if s["finder"]:
            drawing["finder"] = True
        if s["wheels"] is not None:
            from drone_accessory_ring import focus_lens,prescription
            drawing.update(wheels=s["wheels"],die=prescription(),focus_insert=focus_lens()[0])
        if s["protected"]:
            from drone_accessory_ring import SEATS
            drawing["protected"] = SEATS
        driven=bool(scan_deg and part.cased and s["finder"] and s["wheels"])
        if driven:
            from drone_roll import SHELL_RX
            if s["splitter"]=="ruled":
                from drone_mirror_block import RULING
                drawing["ruling"]=RULING
            elif isinstance(s["splitter"],dict):
                from drone_mirror_block import RULING
                drawing["ruling"]=dict(s["splitter"],thickness_m=RULING["thickness_m"])
            if any(s["trim_deg"]):
                drawing["trim_deg"]=s["trim_deg"]
            drawing.update(driven=True,load_sleeve=SHELL_RX,mirror_block=10,common_um=s["common_um"],spacing_um=s["spacing_um"],index=s["index"],route=s["route"],closed=s["closed"],stereo=s["stereo"],marks=s["marks"],mark_mm=s["mark_mm"],cap=s["cap"])
        if s["sample"]!="paper" and s["range_mm"]!=17:
            drawing=dict(drawing,sample=s["sample"],stretch=s["stretch"])
        suffix = "" if part==Projector() else "-"+hashlib.sha256(json.dumps(drawing,sort_keys=True).encode()).hexdigest()[:16]
        path = disk/("forward"+suffix+".lightbake")
        parent = bake.meta["sha256"]
        bake = LightBake(path) if (path/"bake.json").exists() else part.fit(bake,path,sample=s["sample"] if s["range_mm"]!=17 else "paper",stretch=s["stretch"],scan_deg=scan_deg,finder=s["finder"],wheels=s["wheels"],protected=s["protected"],driven=driven,stereo=s["stereo"],marks=s["marks"],mark_mm=s["mark_mm"],cap=s["cap"],index=s["index"],route=s["route"],closed=s["closed"],splitter=s["splitter"],common_um=s["common_um"],spacing_um=s["spacing_um"],trim_deg=s["trim_deg"])
        notes = bake.meta["notes"]
        if (driven and notes.get("trim_deg",[0.]*4)!=s["trim_deg"] or driven and notes.get("splitter","bare")!=s["splitter"] or notes.get("parent")!=parent or asdict(Projector(**notes["drawing"]))!=projector
                or (driven and any(notes.get(k)!=s[k] for k in ("stereo","index","route","closed","marks","mark_mm","cap","common_um","spacing_um"))) or notes.get("driven",False)!=driven or notes.get("protected",False)!=s["protected"] or notes.get("wheels")!=s["wheels"] or notes.get("scan_deg")!=scan_deg or notes.get("finder",False)!=s["finder"] or not notes.get("witness")):
            raise ValueError("Incompatible projected bench or witness")
    graph = json.loads((bake.folder/"experiment.json").read_text())
    witness = bake.folder/("scan-witness.json" if bake.meta["notes"].get("scan_deg") else "witness.json")
    measured = json.loads(witness.read_text()) if witness.exists() else None
    if measured and (measured["drawing"]!=projector or measured["roots"]!=bake.rays_traced()):
        measured = None
    return bake,None,dict(bake=bake.folder.name,job=bake.meta["sha256"],projector=projector,card_reading=measured,
        volumes=[],glass=[],optics={},sources=bake.meta["sources"],lanes_um=bake.meta["lanes_um"],
        parts=bake.meta["notes"].get("parts",[]),origin_m=bake.meta["notes"]["origin_m"],
        assembly=graph["optics"],head=graph.get("projector"),range_calibration=calibration)


def fitted(disk,s):
    if s["field"] in TELEMETRY_FIELDS:
        filename = "telemetry-fold.json" if s["field"]=="telemetry_fold" else "telemetry-head.json"
        entry = json.loads((disk/filename).read_bytes())
        bake = LightBake(disk/entry["bake"])
        bake.verify()
        notes = bake.meta["notes"]
        if notes.get("source")!=Path(filename).stem:
            raise ValueError("Expected the saved telemetry camera head")
        return bake,None,dict(bake=bake.folder.name,job=bake.meta["sha256"],volumes=[],glass=[],
            optics={},parts=notes["parts"],sources=bake.meta["sources"],lanes_um=bake.meta["lanes_um"],
            origin_m=notes["origin_m"],source_sha256=notes.get("source_sha256",notes.get("publication_mesh_sha256")),
            inputs=notes["inputs"],prescriptions=notes.get("prescriptions",[]))
    if s["field"] in FIXED_FIELDS:
        bake=LightBake(disk/"fixed.lightbake")
        if bake.meta["notes"]["source"]!="fixed-array":
            raise ValueError("Expected the six-input fixed optical assembly")
        return bake,None,dict(bake=bake.folder.name,job=bake.meta["sha256"],volumes=[],
            glass=[],optics={},parts=bake.meta["notes"]["parts"],sources=bake.meta["sources"],
            head=json.loads((bake.folder/"experiment.json").read_text()),
            lanes_um=bake.meta["lanes_um"],origin_m=bake.meta["notes"]["origin_m"])
    if s["field"] in ASSEMBLY_FIELDS:
        return fitted_bank(disk,s)
    spec,lens,spacing = optics(s)
    product = s["field"]=="wheel"
    key = "turret" if product else f"receiver-{s['trim']}-{s['bore']}"
    if any(s["bend"]) or lens.relief or product:
        key += "-"+hashlib.sha256(json.dumps([s["bend"],s["trim"],s["bore"],s["insert"]],sort_keys=True).encode()).hexdigest()[:16]
    info,fields = pupil(GREEN,spec,lens,spacing=spacing)
    target = disk/(key+".lightbake")
    if not (target/"bake.json").exists():
        setup(target,section=not product,opal=not product,reducer=True,product=product,
              spec=spec,spacing_m=spacing,design=lens)
    bake = LightBake(target)
    fixture,tri,_ = bake.fixtures()
    volumes = []
    for body in fixture["volume_bodies"]:
        start = body["start"]
        xyz = tri[start:start+body["count"]].reshape(-1,3)
        volumes.append(dict(id=body["part"],start=start,count=body["count"],
                            min_m=xyz.min(0).tolist(),max_m=xyz.max(0).tolist()))
    return bake,fields,dict(bake=key,job=bake.meta["sha256"],optics=info,plate_m=spec.plate,
        stop_diameter_m=2*spec.stop,foil_m=spec.foil,snoot_bore_m=spec.snoot_bore_m,
        snoot_length_m=(lens.snoot(spec)[1]-lens.snoot(spec)[0] if s["bore"] else 0.),
        lens_separation_m=spacing,glass=lens.glass(),volumes=volumes,
        parts=bake.meta["notes"].get("parts",[]),section=bake.meta["notes"].get("section",[]))


def system_columns(matrix,rhs):
    """Upper triangle and RHS in the machine-law stage's input order."""
    keys = "abcde" if len(rhs)==5 else "ab"
    if matrix.shape!=(len(keys),len(keys)) or rhs.shape!=(len(keys),):
        raise ValueError("Expected a two-face or complete train system")
    values = {a+b:float(matrix[i,j]) for i,a in enumerate(keys) for j,b in enumerate(keys) if j>=i}
    values.update({"r"+k:float(x) for k,x in zip(keys,rhs)})
    return values


class Tuner:
    """The page only requests settings and reads the latest complete frame."""
    def __init__(self,disk):
        self.disk = Path(disk)
        self.lock = threading.Condition()
        self.wanted = DEFAULT.copy()
        self.fixed_available = (self.disk/"fixed.lightbake"/"bake.json").is_file()
        self.lease = 0.
        self.serial = 0
        self.latest = None
        self.status = "Starting"
        self.error = None
        self.paused = False
        self.calibration = None
        self.solve_lock = threading.Lock()
        self.witness = None
        self.proposal = None
        self.fit_state = None
        self.ticket = 0
        self.response = None
        self.calorimeter = None
        self.delivery_bench = None
        self.finder = None
        self.finder_lock = threading.Lock()
        self.disk.mkdir(parents=True,exist_ok=True)
        threading.Thread(target=self._produce,daemon=True).start()

    def _calibrate(self):
        from drone_phase_bench import rim_test,fixture
        path = self.disk/"rim-zones.json"
        cal = json.loads(path.read_text()) if path.exists() else {}
        if cal.get("frame")!="instrument" or cal.get("wavelength_m")!=GREEN:
            rim_test(fixture(WHEEL_HEAD,metrology=False),GREEN,self.disk)
            cal = json.loads(path.read_text())
        self.calibration = cal

    def _inspect(self,order):
        from diagram_fit import solve,tensor_solve,wave_picture
        with self.lock:
            if not self.latest or self.latest["settings"]!=self.wanted or checked(order.get("settings"))!=self.wanted:
                raise ValueError("Wait for the requested view to finish fitting")
            s,fields = self.latest["settings"],self.fields
            if s["field"] in ASSEMBLY_FIELDS:
                raise ValueError("Select the single-channel bench for a reducer fit")
            if order["op"]=="pick":
                col,row = (server._number(order.get(k),k,0,WIDTH-1,True) for k in ("x","y"))
                index = int(self.pick[row,col])
                for body in self.geometry["volumes"]:
                    if body["start"]<=index<body["start"]+body["count"]:
                        return dict(body=body)
                return dict(body=None)
        if order["op"]=="align":
            from drone_registration import AlignmentBench
            part = s["insert"]
            if not part or "witness_nm" not in part or "alignment" in part:
                raise ValueError("Fabricate or reseat an insert first")
            if not self.solve_lock.acquire(blocking=False):
                raise ValueError("An optical fit is already running")
            try:
                spec,lens,spacing = optics(s)
                master = replace(lens.relief,heights_nm=tuple(part["witness_nm"]),serial="",shift_um=(0.,0.))
                design = replace(lens,relief=master)
                key = (spec,design,spacing)
                if self.witness is None or self.witness[0]!=key:
                    self.witness = (key,AlignmentBench(spec,design,1,spacing))
                aligned,receipt = self.witness[1].align(lens.relief)
                with self.lock:
                    if self.wanted!=s:
                        raise ValueError("The cartridge changed during registration")
                return dict(insert=dict(part,shift_um=list(aligned.shift_um),alignment=receipt))
            finally:
                self.solve_lock.release()
        if order["op"] in ("fabricate","reseat"):
            from drone_registration import fabricate,reseat
            from secrets import randbits
            plate = insert_part(s["insert"])
            if plate is None or plate.form!="smooth":
                raise ValueError("Seat a continuous relief first")
            radius = server._number(order.get("clearance"),"seating radius",0.,2.,False)
            if order["op"]=="fabricate":
                if plate.serial:
                    raise ValueError("Fit the master profile again before fabricating another part")
                sigma = server._number(order.get("sigma"),"figure error in nm",0.,STOCK_NM,False)
                plate = fabricate(plate,randbits(48),sigma)
            if not plate.serial:
                raise ValueError("Fabricate this part before remounting it")
            plate = reseat(plate,randbits(48),radius)
            part = dict(s["insert"],serial=plate.serial,heights_nm=list(plate.heights_nm),
                        shift_um=list(plate.shift_um))
            part.pop("alignment",None)
            if order["op"]=="fabricate":
                part.update(witness_nm=s["insert"]["heights_nm"],figure_nm=sigma)
            if "witness_nm" in part:
                part["clearance_um"] = radius
            return dict(insert=part)
        if s["field"]!="rim" or s["side"] not in ("right","left"):
            raise ValueError("View the foil along its axis first")
        if order["op"]=="wave":
            phase = order.get("phase",False)
            if type(phase) is not bool:
                raise ValueError("Phase display must be on or off")
            return dict(png=wave_picture(fields,field_view(s),order.get("face"),phase),pitch_m=fields["dx"])
        if not self.solve_lock.acquire(blocking=False):
            raise ValueError("A fit is already in progress")
        try:
            if order["op"]=="solve":
                which = order.get("lens")
                if which=="relief" and order.get("backend")=="wasm":
                    raise ValueError("The radial fit uses the workstation tensor solver")
                if which not in ("train","relief"):
                    which = server._number(which,"lens",0,1,True)
                web = order.get("backend") in ("wasm","interactive")
                trial = solve(*optics(s),which,order.get("points"),FIELDS["rim"][1]*UM,
                              goal=order.get("goal"),face=order.get("face"),web=web)
                if not web:
                    with self.lock:
                        if self.wanted!=s:
                            raise ValueError("Optics changed during the fit")
                        self.proposal = dict(trial,original=s,backend="AbstractTensor")
                        return self.proposal
                steps,meta = trial
                meta["backend"] = ("AbstractTensor WebAssembly" if order["backend"]=="wasm"
                                   else "AbstractTensor")
                delta = None
            else:
                if not self.fit_state or order.get("ticket")!=self.ticket or self.fit_state[0]!=s:
                    raise ValueError("The fit changed. Start it again")
                _,steps,meta,system = self.fit_state
                delta = (tensor_solve(*system) if meta["backend"]=="AbstractTensor" else
                         np.asarray(order.get("correction"),float))
                size = len(system[1])
                if delta.shape!=(size,) or not np.isfinite(delta).all():
                    raise ValueError(f"Expected {size} finite corrections from the lens solver")
            self.fit_state = None
            try:
                matrix,rhs = steps.send(delta)
            except StopIteration as finished:
                with self.lock:
                    if self.wanted!=s:
                        raise ValueError("Optics changed during the fit")
                    self.proposal = dict(finished.value,**meta,original=s)
                    return self.proposal
            self.ticket += 1
            self.fit_state = (s,steps,meta,(matrix,rhs))
            reply = dict(ticket=self.ticket,progress=meta["progress"])
            if meta["backend"]=="AbstractTensor WebAssembly":
                reply["system"] = system_columns(matrix,rhs)
            return reply
        finally:
            self.solve_lock.release()

    def _output(self,order):
        from diagram_emission import measure
        with self.lock:
            if (not self.latest or self.wanted!=self.latest["settings"] or self.response is None
                    or self.latest["output_key"]!=order.get("key")):
                raise ValueError("Wait for a matching emission bake")
            record = self.response
            head = self.geometry["head"]
            settings=self.latest["settings"]
        if order["op"]=="fit_mirrors":
            from drone_mirror_texture import fit_settings
            proposal=fit_settings(record,settings,order.get("free"),order.get("goal","card"),order.get("offset_mm",[0.,0.]))
            controlled(settings,proposal["changes"])
            return proposal
        if order["op"]=="texture":
            from drone_mirror_texture import solve
            if not len(record["plate_samples"]):
                raise ValueError("Choose a paired head with measured incident light")
            return solve(record)
        if order["op"]=="matrix":
            # Only a fixed assembly, pose and card can share this pair of matrices.
            return dict(schema="dark-studio-emission-v1",summary=measure(record),
                **{key:value.tolist() if isinstance(value,np.ndarray) else value
                   for key,value in record.items()})
        if order["op"]=="finder":
            if not self.finder_lock.acquire(blocking=False):
                raise ValueError("A finder exposure is already in flight")
            try:
                if not order.get("enabled",True):
                    if self.finder:
                        self.finder.host.close()
                    self.finder = None
                    return dict(closed=True)
                from drone_finder_view import Finder
                levels = order.get("levels")
                if not isinstance(levels,list) or len(levels)!=len(record["sources"]):
                    raise ValueError("One drive level per emitter required")
                levels = [server._number(v,"drive",0.,1.) for v in levels]
                if not self.finder:
                    path = self.disk/"finder-studio.json"
                    if not path.exists():
                        raise ValueError("This bench has no configured Studio Phong finder")
                    self.finder = Finder(path)
                return self.finder.view(order["key"],head,record,levels)
            finally:
                self.finder_lock.release()
        if order["op"]=="heat":
            from diagram_thermal import thermal_card,expose
            dose = server._number(order.get("dose"),"absorbed µJ",0,10000)*1.e-6
            duration = server._number(order.get("duration"),"exposure ms",.01,1000)*.001
            levels = np.asarray(order.get("levels"),float)
            if levels.shape!=(5,) or not np.isfinite(levels).all() or np.any((levels<0)|(levels>1)):
                raise ValueError("Select five relative drives")
            hit = record["hit"]
            weights = record["fraction"][hit]*levels[record["source"][hit]]
            from studio_witness import witness_node
            card=witness_node(head)
            if card.get("sample")=="sensor":
                raise ValueError("Use the sensor readout or mount a thermal sample")
            from studio_witness import balloon_trial,absorption
            calibration=self.disk/"witness-calibration.json"
            ref=json.loads(calibration.read_bytes()).get(card.get("sample"),{}) if calibration.is_file() else {}
            if card.get("sample")=="balloon":
                from witness_sprite import animation
                with self.solve_lock:
                    trial=balloon_trial(card,record,levels,absorbed_j=dose,exposure_s=duration,calibration=ref)
                    encoded=base64.b64encode(animation(trial)).decode("ascii")
                return dict(animation=encoded,hits=int(np.count_nonzero(trial["weights"])),
                    **{k:v for k,v in trial.items() if not isinstance(v,np.ndarray)})
            alpha=absorption(card["material"],record["wave_m"][hit],ref.get("spectra"))
            calibrated=bool(np.isfinite(alpha[weights>0]).all())
            if calibrated:
                weights*=np.nan_to_num(alpha)
            # Each test starts at ambient. Reuse only the immutable domain.
            with self.solve_lock:
                key = (card["material"],tuple(card["body_half_extent_m"]))
                if not self.calorimeter or self.calorimeter[0]!=key:
                    self.calorimeter = (key,thermal_card(card))
                assembly = self.calorimeter[1]
                state = assembly.copy_shallow()
                try:
                    trial = expose(assembly,record["card_yz_m"][hit],weights,
                                   absorbed_j=dose,exposure_s=duration,cool_s=.25)
                finally:
                    assembly.restore(state)
            trial.update(calibrated_bands=calibrated)
            return {k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in trial.items()}

    def request(self,order):
        if order.get("op")=="telemetry_ray_stops":
            capture = self.disk/"telemetry-source-ray-stops"
            notes = capture/"ray-stops.json"
            if not notes.is_file():
                return dict(status="preparing")
            revision = str(notes.stat().st_mtime_ns)
            if order.get("revision")==revision:
                return dict(status="unchanged")
            return dict(status="ready",revision=revision,reading=json.loads(notes.read_bytes()),
                        jpg=base64.b64encode((capture/"ray-stops.jpg").read_bytes()).decode("ascii"))
        if order.get("op")=="telemetry_roll_scan":
            scan = self.disk/"telemetry-source-roll-scan.json"
            return json.loads(scan.read_bytes()) if scan.is_file() else dict(status="waiting",results=[])
        if order.get("op")=="pose_schedule":
            from diagram_pose_schedule import compile_schedule
            document = order.get("document")
            if document is None:
                example = Path(__file__).with_name("examples")/"telemetry-roll-poses.json"
                document = json.loads(example.read_text(encoding="utf-8-sig"))
            return dict(document=document, **compile_schedule(document))
        if order.get("op")=="pose_frame":
            key = order.get("key")
            if not isinstance(key,str) or len(key)!=64 or any(c not in "0123456789abcdef" for c in key):
                raise ValueError("Expected a baked pose key")
            path = self.disk/"telemetry-pose-frames"/(key+".jpg")
            if not path.is_file():
                path = Path(__file__).with_name("examples")/"telemetry-roll-poses"/(key+".jpg")
            return dict(jpg=base64.b64encode(path.read_bytes()).decode("ascii") if path.is_file() else None)
        if order.get("op")=="telemetry_prescriptions":
            entry = json.loads((self.disk/"telemetry-fold.json").read_bytes())
            notes = LightBake(self.disk/entry["bake"]).meta["notes"]
            return dict(inputs=notes["inputs"],lenses=notes["prescriptions"],max_bounces=notes.get("max_bounces"))
        if order.get("op")=="work_camera":
            from drone_work_view import work_camera
            with self.solve_lock:
                return work_camera(order.get("zoom"),order.get("diffuse"),mask=order.get("mask","qr"))
        if order.get("op")=="delivery_heat":
            from diagram_thermal import DeliveryCalorimeter
            # Independent bench exposure. Never substitute a fiber-fed beam
            # for the coherent source in the active diagram or its baked matrix.
            with self.solve_lock:
                if self.delivery_bench is None:
                    self.delivery_bench = DeliveryCalorimeter()
                return self.delivery_bench.expose(order.get("levels"),
                    server._number(order.get("duration"),"exposure ms",.01,1000)*.001,
                    order.get("losses"),
                    limit_w=server._number(order.get("limit_w",20.),"supply W",0.,20.))
        if order.get("op")=="controls":
            return control_description()
        if order.get("op")=="poses":
            path = self.disk/"receiver-poses.json"
            if not path.is_file():
                raise ValueError("No receiver captures installed here. Load a pose set from disk.")
            return json.loads(path.read_bytes())
        if order.get("op") in ("matrix","heat","finder","texture","fit_mirrors"):
            return self._output(order)
        if order.get("op") in ("wave","solve","correction","pick","fabricate","reseat","align"):
            return self._inspect(order)
        with self.lock:
            if order.get("op")=="export":
                if not self.latest or self.latest["settings"]!=self.wanted or self.latest["serial"]!=order.get("serial"):
                    raise ValueError("Hold the current frame before exporting")
                return self._export(order)
            if order.get("op") in ("set","control"):
                self.wanted = (controlled(self.wanted,order.get("changes"))
                    if order["op"]=="control" else checked(order.get("settings")))
                self.error = None
                self.paused = False
            elif order.get("op")=="pause":
                self.paused = bool(order.get("paused"))
            elif order.get("op")!="frame":
                raise ValueError("Unknown diagram request")
            self.lease = time.monotonic()+8
            self.lock.notify()
            latest = self.latest
            def installed(stem):
                return all((self.disk/"stages"/name).is_file() for name in
                           (stem+".batch.wasm",stem+".batch.abi.json","turing-wasm-shell.js"))
            return dict(status=self.status,paused=self.paused,error=self.error,settings=self.wanted,fixed_available=self.fixed_available,
                        telemetry_available=(self.disk/"telemetry-head.json").is_file(),
                        telemetry_fold_available=(self.disk/"telemetry-fold.json").is_file(),
                        distances_mm=DISTANCES,samples={k:v[0] for k,v in __import__("studio_witness").SAMPLES.items()},compiled=installed("diagram_curvature"),compiled_train=installed("diagram_train"),
                        frame=latest if latest and order.get("after")!=latest["serial"] else None)

    def _export(self,order):
        row = self.latest
        points = np.asarray(order.get("points"),float)
        if points.shape!=(2,3) or not np.isfinite(points).all():
            raise ValueError("Two finite cursor positions required")
        delta = points[1]-points[0]
        profile = {k:v for k,v in row.items() if k!="jpg"}
        profile.update(schema="dark-studio-diagram-v1",frame="splitter pole, Y up",unit="m",
            geometry=self.geometry,calibration=self.calibration,
            calipers=dict(points_m=points.tolist(),delta_m=delta.tolist(),distance_m=float(np.linalg.norm(delta)),
                          projected_delta_m=field_view(row["settings"]).local(delta)[[0,2]].tolist()))
        if row["settings"]["field"] in ASSEMBLY_FIELDS:
            profile.update(frame="collector datum, +X forward, +Y up",calibration=None)
            return profile
        fit = self.proposal
        if fit:
            travel = fit["trim_um"] if fit["lens"]=="train" else fit["original"]["trim"]
            expected = fit["original"]["insert"]
            if fit["lens"]=="relief":
                expected = {k:fit["relief"][k] for k in ("form","heights_nm","front","rear","shift_um","serial")}
                expected = json.loads(json.dumps(expected))
            if (row["settings"]["insert"]==expected and row["settings"]["bend"]==fit["bend"] and row["settings"]["trim"]==travel
                    and row["settings"]["bore"]==fit["original"]["bore"]):
                profile["fit"] = fit
        return profile

    def _produce(self):
        bake = live = shape = assembly = None
        while True:
            with self.lock:
                active = time.monotonic()<self.lease and not self.paused and not self.error
                if not active:
                    if live and time.monotonic()>=self.lease:
                        live.close()
                        live = shape = None
                    self.lock.wait(timeout=2.)
                    continue
                s = self.wanted.copy()
            try:
                bank = s["field"] in ASSEMBLY_FIELDS
                if s["field"]=="rim" and self.calibration is None:
                    self.status = "Calibrating T4 rim"
                    self._calibrate()
                key = (s["field"]=="wheel",s["trim"],s["bore"],tuple(s["bend"]),s["insert"])
                if bank:
                    key = ("crown",) if s["field"]=="crown" else ("projector",s["aim_y"],s["aim_z"],s["vertex"],
                        s["range_mm"],s["focus_trim_um"],s["exit_mm"],s["cased"],s["focal_mm"],
                        s["scanner"],s["fast_deg"],s["slow_deg"],s["finder"],s["wheels"],s["protected"],s["stereo"],s["marks"],s["mark_mm"],s["cap"],s["sample"],s["stretch"],s["index"],s["route"],s["splitter"],s["common_um"],s["spacing_um"],tuple(s["trim_deg"]),tuple(s["closed"]))
                if s["field"] in FIXED_FIELDS:
                    key=("fixed",)
                if s["field"] in TELEMETRY_FIELDS:
                    manifest = "telemetry-fold.json" if s["field"]=="telemetry_fold" else "telemetry-head.json"
                    key = (s["field"], (self.disk/manifest).stat().st_mtime_ns)
                if key!=assembly:
                    self.status = "Fitting optics"
                    if live:
                        live.close()
                    live = shape = assembly = None
                    bake,fields,geometry = fitted(self.disk,s)
                    emission = response = None
                    if bank and geometry.get("head") and s["wheels"]:
                        from diagram_emission import Emission,measure
                        emission = Emission(bake).saved(bake)
                        if emission.roots>=85000 or (s["sample"] in ("sensor","balloon") and emission.roots and np.all(emission.launch>0)):
                            response = emission.bake()
                    assembly = key
                view = field_view(s)
                first_saved=False
                cutaway = s["field"]=="telemetry_fold" and not s["cased"]
                view_key = (view,cutaway)
                if shape!=view_key:
                    self.status = "Registering view"
                    name = "tune-"+s["field"]+"-"+s["side"]+("-section-"+str(WIDTH) if s["field"] in FIXED_FIELDS else "")
                    if cutaway:
                        name += "-cutaway"
                    bake.add_view(name,view)
                    if s["field"] in FIXED_FIELDS:
                        from drone_fixed_exposure import CUTAWAY
                        bake.surfaces(name,omit_roles=CUTAWAY)
                    if cutaway:
                        bake.surfaces(name,omit_roles=("fold-shield-panel","coolant-jacket-shell","coolant-jacket-cap",
                            "coolant-jacket-liner","radiator-fin","reader-jacket","spherical-shell","mirror-block","cowl-face"))
                    if live is None:
                        live = LiveLight(bake,name,history=s["history"],ray_budget=800 if s["field"]=="telemetry_fold" else 6144 if bank else 128,gpu=False,
                                         map_rays=emission.terminal.disperse if emission else None)
                        first_saved=bool(live.window.bursts)
                    else:
                        live.window = LightWindow(bake,name,s["history"])
                    scale = None
                    shape = view_key
                    first = live.seed
                live.window.history = s["history"]
                start = time.monotonic()
                if not first_saved:
                    roots,rays = live.trace()
                    live.window.add(rays,roots)
                if not first_saved and emission and (response is None or response["roots"]<85000):
                    emission.add(rays,roots)
                    if emission.roots>=85000 or (s["sample"] in ("sensor","balloon") and (response is None or emission.roots>=max(3200,2*response["roots"])) and np.all(emission.launch>0)):
                        response = emission.bake()
                if response is not None:
                    geometry["card_reading"] = measure(response)
                film = live.window.film()
                if not scale or (bank and set(scale)!=set(bake.meta["sources"])):
                    scale = exposures(bake,film,{src:1. for src in bake.meta["sources"]})
                drive = dict(zip(DRIVE_ORDER,s["drive"],strict=True)) if s.get("drive") is not None else {}
                gains = {k:v*s["light"]*drive.get(k,1.) for k,v in scale.items()}
                display = {}
                if bank:
                    from drone_five_focus import diagram_colours
                    display["lane_rgb"] = diagram_colours(bake)
                frame = drawn(bake,name,film,gains,parts=s["parts"],bloom=.035,outlines=.72,**display)
                photo = base64.b64encode(jpeg(frame,quality=94)).decode()
                point,span = field_dimensions(s)
                info = geometry["optics"]
                elapsed = time.monotonic()-start
                with self.lock:
                    if s!=self.wanted or self.paused:
                        continue
                    self.serial += 1
                    self.geometry,self.fields = geometry,fields
                    self.response = response
                    self.pick = None if bank else glass_triangles(bake,name)
                    self.latest = dict(jpg=photo,serial=self.serial,settings=s,seed=live.seed-1,
                        live_bursts=live.seed-first,history_bursts=live.window.history,
                        projector=geometry.get("projector"),range_calibration=geometry.get("range_calibration"),
                        card_reading=geometry.get("card_reading"),
                        output_key=(geometry["bake"]+"@"+str(response["roots"])) if response is not None else None,
                        output_roots=emission.roots if emission else 0,
                        retained_per_burst=math.exp(-1/live.window.history),seconds=elapsed,gains=gains,
                        basis=view.basis.tolist(),centre_m=(np.asarray(point)*UM).tolist(),
                        span_m=span*UM,width=WIDTH,pitch_m=span*UM/WIDTH,
                        glass=geometry["glass"],admitted=info.get("admitted"),outside_stop=info.get("outside_stop"),
                        spread_nm=info.get("opl_span_nm"),spacing_um=info.get("spacing_um"),
                        zones=self.calibration["zones"] if s["field"]=="rim" else [])
                    self.status = "Live"
                time.sleep(max(0.,.08-elapsed))
            except Exception as exc:
                import traceback
                traceback.print_exc()
                with self.lock:
                    if s==self.wanted:
                        self.error = str(exc)
                        self.status = "Stopped"
                if live:
                    live.close()
                live = shape = assembly = None


if __name__=="__main__":
    import sys
    from light_table_desk import serve
    folder = Path(sys.argv[1])
    serve(folder,int(sys.argv[2]),tuner=Tuner(folder))
