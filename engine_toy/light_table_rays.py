"""Native Dark Studio exposure of the table currently selected in the desk."""
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Condition, Thread
from time import monotonic


class TableRays:
    """One camera per local desk. A web request reads the last completed frame."""

    def __init__(self, disk):
        self.disk = Path(disk)
        self.lock = Condition()
        self.wanted = None
        self.lease = 0.
        self.frame = None
        self.serial = 0
        self.status = "Ready"
        self.error = None
        Thread(target=self._run,daemon=True,name="table-rays").start()

    def request(self, path, request):
        side = request.get("side","top")
        part = request.get("part")
        history = request.get("history",12)
        if side not in ("top","front","right") or (part is not None and not isinstance(part,str)):
            raise ValueError("Choose a table view and an optional part.")
        if type(history) is not int or not 1<=history<=120:
            raise ValueError("History is 1 to 120 bursts.")
        key = (path,path.stat().st_mtime_ns,side,part)
        with self.lock:
            if key != self.wanted:
                self.wanted = key
                self.frame = self.error = None
                self.status = "Preparing the table"
            self.history = history
            self.lease = monotonic()+6.
            self.lock.notify()
            frame = self.frame if self.serial!=request.get("after") else None
            return dict(table=path.stem,status=self.status,error=self.error,frame=frame)

    def _camera(self, path, side, part):
        import numpy as np
        import light_table_layout as table
        from camera_designer.beam_diagram import OverheadPlane

        scene = table.load(path)
        board = scene["board"]
        center = np.array([0.,0.,0.])
        half = np.array([board["width_m"]/2,scene["beam_height_m"],board["depth_m"]/2])
        if part is not None:
            selected = table._by_id(scene).get(part)
            if selected is not None:
                frames = table._frames(scene)
                rotation,at,_ = frames[part]
                low,high = table._box(selected["item"])
                center = at+rotation @ ((low+high)/2)
                half = np.abs(rotation) @ ((high-low)/2)
        axes = OverheadPlane((0.,1.),(0.,1.),1,side).basis
        x,_,y = axes @ center
        width,_,height = np.maximum(np.abs(axes) @ half, .012)*1.20
        height = max(height,width*.50)
        return OverheadPlane((x-width,x+width),(y-height,y+height),720,side)

    def _run(self):
        current, temp, live, gains = None,None,None,None
        failed = None
        while True:
            with self.lock:
                key = self.wanted if monotonic()<self.lease else None
                history = getattr(self,"history",12)
            if key!=current or key is None:
                if live is not None:
                    live.close()
                    live = None
                if temp is not None:
                    temp.cleanup()
                    temp = None
                current,gains,failed = key,None,None
            if key is None or failed==key:
                with self.lock:
                    self.lock.wait(timeout=.25)
                continue
            try:
                if live is None:
                    from dark_photo_server import make_table_bake
                    from camera_designer.light_window import LiveLight
                    path,_,side,part = key
                    temp = TemporaryDirectory(prefix="table-rays-",dir=self.disk)
                    bake = make_table_bake(Path(temp.name),path)
                    camera = self._camera(path,side,part)
                    bake.add_view("viewer",camera)
                    live = LiveLight(bake,"viewer",history=history,ray_budget=192,gpu=False)
                from camera_designer.light_bake_picture import drawn, exposures
                from camera_designer.light_window import jpeg
                live.window.history = history
                live.step()
                film = live.window.film()
                if not gains:
                    gains = exposures(bake,film,{src:3. for src in bake.meta["sources"]})
                photo = b64encode(jpeg(drawn(bake,"viewer",film,gains,parts=3.,outlines=.8))).decode()
                with self.lock:
                    if key==self.wanted:
                        self.serial += 1
                        self.frame = dict(serial=self.serial,jpg=photo,bursts=live.window.bursts,
                                          sources=bake.meta["sources"],side=key[2],part=key[3])
                        self.status = "Live"
                    self.lock.wait(timeout=.12)
            except Exception as exc:
                if live is not None:
                    live.close()
                    live = None
                if temp is not None:
                    temp.cleanup()
                    temp = None
                failed = key
                with self.lock:
                    if key==self.wanted:
                        self.status,self.error = "No ray frame",str(exc)
