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
ASSEMBLY_FIELDS = {"crown","projector","facet","forward","scanner"}
DEFAULT = dict(aim_y=0.,aim_z=0.,vertex=5.,range_mm=17,focus_trim_um=0.,scanner=False,finder=False,wheels=None,protected=False,fast_deg=0.,slow_deg=0.,exit_mm=4.8,cased=True,field="head",side="top",history=24,light=3.,parts=4.,bore=120,trim=0,bend=[0.,0.,0.,0.],insert=None)
WIDTH = 640


def checked(raw):
    server._only(raw,DEFAULT,"tuner")
    row = {**DEFAULT,**raw}
    if row["side"] not in tuple(DIAGRAM_SIDES) or row["field"] not in tuple(FIELDS):
        raise ValueError("Choose a known view and field")
    if row["bore"] not in (0,120,140,160) or type(row["bore"]) is not int:
        raise ValueError("Choose an available snoot")
    for key,lo,hi,whole in (("trim",-TRAVEL_UM,TRAVEL_UM,False),("history",1,160,True),
                            ("light",0,30,False),("parts",0,12,False)):
        row[key] = server._number(row[key],key,lo,hi,whole)
    for k,lo,hi in (("aim_y",-300,300),("aim_z",-300,300),("vertex",4,7)):
        row[k] = server._number(row[k],k,lo,hi,False)
    row["range_mm"] = server._number(row["range_mm"],"range",17,max(DISTANCES),True)
    if row["range_mm"] not in (17,*DISTANCES) or type(row["cased"]) is not bool:
        raise ValueError("Choose a measured distance and a casing state")
    if type(row["scanner"]) is not bool or (row["scanner"] and row["range_mm"]<35):
        raise ValueError("The steering head needs at least 35 mm of unfolded distance")
    if type(row["finder"]) is not bool or (row["finder"] and (not row["scanner"] or row["range_mm"]<50)):
        raise ValueError("The colour finder needs the steering head and a path of at least 50 mm")
    if type(row["protected"]) is not bool or (row["protected"] and row["wheels"] is None):
        raise ValueError("Mount the accessory ring before the cowl")
    if row["wheels"] is not None:
        from drone_accessory_ring import validate
        row["wheels"] = validate(row["wheels"])
        if not row["finder"]:
            raise ValueError("The ring needs the steering head and RGB finder")
    if row["field"]=="scanner" and not row["scanner"]:
        raise ValueError("Fit the steering head for its detail view")
    for key,limit in (("fast_deg",1.),("slow_deg",1.4)):
        row[key] = server._number(row[key],key,-limit,limit)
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
        b = s["range_mm"]+3
        return [(a+b)*500,0,0],(b-a)*1000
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
    part = Projector(y_um=s["aim_y"],z_um=s["aim_z"],vertex_mm=s["vertex"])
    if s["range_mm"]==17:
        return part,None
    base,_,_ = fitted_bank(disk,{**s,"range_mm":17,"scanner":False,"finder":False,"wheels":None,"protected":False,"aim_y":0.,"aim_z":0.,"vertex":5.})
    cache = disk/"range-focus.json"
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
        suffix = "" if part==Projector() else "-"+hashlib.sha256(json.dumps(drawing,sort_keys=True).encode()).hexdigest()[:16]
        path = disk/("forward"+suffix+".lightbake")
        parent = bake.meta["sha256"]
        bake = LightBake(path) if (path/"bake.json").exists() else part.fit(bake,path,scan_deg=scan_deg,finder=s["finder"],wheels=s["wheels"],protected=s["protected"])
        notes = bake.meta["notes"]
        if (notes.get("parent")!=parent or asdict(Projector(**notes["drawing"]))!=projector
                or notes.get("protected",False)!=s["protected"] or notes.get("wheels")!=s["wheels"] or notes.get("scan_deg")!=scan_deg or notes.get("finder",False)!=s["finder"] or not notes.get("witness")):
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
            card, = (n for n in head["nodes"] if n["part_role"]=="aim-card")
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
            return {k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in trial.items()}

    def request(self,order):
        if order.get("op") in ("matrix","heat","finder"):
            return self._output(order)
        if order.get("op") in ("wave","solve","correction","pick","fabricate","reseat","align"):
            return self._inspect(order)
        with self.lock:
            if order.get("op")=="export":
                if not self.latest or self.latest["settings"]!=self.wanted or self.latest["serial"]!=order.get("serial"):
                    raise ValueError("Hold the current frame before exporting")
                return self._export(order)
            if order.get("op")=="set":
                self.wanted = checked(order.get("settings"))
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
            return dict(status=self.status,paused=self.paused,error=self.error,settings=self.wanted,
                        distances_mm=DISTANCES,compiled=installed("diagram_curvature"),compiled_train=installed("diagram_train"),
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
                if not bank and self.calibration is None:
                    self.status = "Calibrating T4 rim"
                    self._calibrate()
                key = (s["field"]=="wheel",s["trim"],s["bore"],tuple(s["bend"]),s["insert"])
                if bank:
                    key = ("crown",) if s["field"]=="crown" else ("projector",s["aim_y"],s["aim_z"],s["vertex"],
                        s["range_mm"],s["focus_trim_um"],s["exit_mm"],s["cased"],
                        s["scanner"],s["fast_deg"],s["slow_deg"],s["finder"],s["wheels"],s["protected"])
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
                        if emission.roots>=85000:
                            response = emission.bake()
                    assembly = key
                view = field_view(s)
                if shape!=view:
                    self.status = "Registering view"
                    name = "tune-"+s["field"]+"-"+s["side"]
                    bake.add_view(name,view)
                    if live is None:
                        live = LiveLight(bake,name,history=s["history"],ray_budget=6144 if bank else 128,gpu=False,
                                         map_rays=emission.terminal.disperse if emission else None)
                    else:
                        live.window = LightWindow(bake,name,s["history"])
                    scale = None
                    shape = view
                    first = live.seed
                live.window.history = s["history"]
                start = time.monotonic()
                roots,rays = live.trace()
                live.window.add(rays,roots)
                if emission and response is None:
                    emission.add(rays,roots)
                    if emission.roots>=85000:
                        response = emission.bake()
                if response is not None:
                    geometry["card_reading"] = measure(response)
                film = live.window.film()
                if not scale:
                    scale = exposures(bake,film,{src:1. for src in bake.meta["sources"]})
                gains = {k:v*s["light"] for k,v in scale.items()}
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
                        output_key=geometry["bake"] if response is not None else None,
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
