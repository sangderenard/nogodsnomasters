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

FIELDS = {
    "train": ([-9000,0,0],19200),
    "head": ([0,0,-600],9600),
    "stop": ([-1900,0,0],1600),
    "rim": ([-(WHEEL_HEAD.input_at-WHEEL_HEAD.foil/2)/UM,0,0],240),
    "wheel": ([-47675,-10850,0],115200),
}
DEFAULT = dict(field="head",side="top",history=24,light=3.,parts=4.,bore=120,trim=0,bend=[0.,0.,0.,0.])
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
    if float(row["trim"]).is_integer():
        row["trim"] = int(row["trim"])
    if not isinstance(row["bend"],list) or len(row["bend"])!=4:
        raise ValueError("Supply both curvature changes for each singlet")
    row["bend"] = [server._number(x,"curvature change",-1.e5,1.e5) for x in row["bend"]]
    if row["field"]=="wheel":
        row.update(trim=0,bore=0,bend=[0.]*4)
    return row


def field_view(s):
    point,span = FIELDS[s["field"]]
    square = dict(side=s["side"],centre_m=(np.array(point)*UM).tolist(),span_m=span*UM)
    return server.camera(dict(angle="overhead-parts",width=WIDTH,square=square))


def optics(s):
    spec = replace(WHEEL_HEAD,snoot_bore_m=s["bore"]*UM)
    lens = Reducer(bend=tuple(s["bend"]))
    spacing = lens.spacing(GREEN)+s["trim"]*UM
    return spec,lens,spacing


def fitted(disk,s):
    spec,lens,spacing = optics(s)
    product = s["field"]=="wheel"
    key = "turret" if product else f"receiver-{s['trim']}-{s['bore']}"
    if any(s["bend"]):
        key += "-"+hashlib.sha256(json.dumps(s["bend"]).encode()).hexdigest()[:16]
    info,fields = pupil(GREEN,spec,lens,spacing=spacing)
    target = disk/(key+".lightbake")
    if not (target/"bake.json").exists():
        setup(target,section=not product,opal=not product,reducer=True,product=product,
              spec=spec,spacing_m=None if product else spacing,design=lens)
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
        self.proposal = None
        self.fit_state = None
        self.ticket = 0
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
            if order["op"]=="pick":
                col,row = (server._number(order.get(k),k,0,WIDTH-1,True) for k in ("x","y"))
                index = int(self.pick[row,col])
                for body in self.geometry["volumes"]:
                    if body["start"]<=index<body["start"]+body["count"]:
                        return dict(body=body)
                return dict(body=None)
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
                if which!="train":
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
                size = 5 if meta["lens"]=="train" else 2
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

    def request(self,order):
        if order.get("op") in ("wave","solve","correction","pick"):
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
                        compiled=installed("diagram_curvature"),compiled_train=installed("diagram_train"),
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
        fit = self.proposal
        if fit:
            travel = fit["trim_um"] if fit["lens"]=="train" else fit["original"]["trim"]
            if (row["settings"]["bend"]==fit["bend"] and row["settings"]["trim"]==travel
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
                if self.calibration is None:
                    self.status = "Calibrating T4 rim"
                    self._calibrate()
                key = (s["field"]=="wheel",s["trim"],s["bore"],tuple(s["bend"]))
                if key!=assembly:
                    self.status = "Fitting optics"
                    if live:
                        live.close()
                    live = shape = assembly = None
                    bake,fields,geometry = fitted(self.disk,s)
                    assembly = key
                view = field_view(s)
                if shape!=view:
                    self.status = "Registering view"
                    name = "tune-"+s["field"]+"-"+s["side"]
                    bake.add_view(name,view)
                    if live is None:
                        live = LiveLight(bake,name,history=s["history"],ray_budget=128,gpu=False)
                    else:
                        live.window = LightWindow(bake,name,s["history"])
                    scale = None
                    shape = view
                    first = live.seed
                live.window.history = s["history"]
                start = time.monotonic()
                live.step()
                film = live.window.film()
                if not scale:
                    scale = exposures(bake,film,{src:1. for src in bake.meta["sources"]})
                gains = {k:v*s["light"] for k,v in scale.items()}
                frame = drawn(bake,name,film,gains,parts=s["parts"],bloom=.035,outlines=.72)
                photo = base64.b64encode(jpeg(frame,quality=94)).decode()
                point,span = FIELDS[s["field"]]
                info = geometry["optics"]
                elapsed = time.monotonic()-start
                with self.lock:
                    if s!=self.wanted or self.paused:
                        continue
                    self.serial += 1
                    self.geometry,self.fields = geometry,fields
                    self.pick = glass_triangles(bake,name)
                    self.latest = dict(jpg=photo,serial=self.serial,settings=s,seed=live.seed-1,
                        live_bursts=live.seed-first,history_bursts=live.window.history,
                        retained_per_burst=math.exp(-1/live.window.history),seconds=elapsed,gains=gains,
                        basis=view.basis.tolist(),centre_m=(np.asarray(point)*UM).tolist(),
                        span_m=span*UM,width=WIDTH,pitch_m=span*UM/WIDTH,
                        glass=geometry["glass"],admitted=info["admitted"],outside_stop=info["outside_stop"],
                        spread_nm=info["opl_span_nm"],spacing_um=info["spacing_um"],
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
