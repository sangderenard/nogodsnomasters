"""Local Studio Phong takes of rigidly posed Machine Sim parts."""
from pathlib import Path
import base64,json
import numpy as np
from meowdoku.studio_phong import StudioPhongSettingsHost


class Take:
    def __init__(self,config,*,size=(1280,800),assets=None):
        cfg = json.loads(Path(config).read_bytes())
        self.unit = cfg["unitM"]
        self.origin = np.asarray(cfg["objectCenter"])
        self.settings = cfg["settings"]
        self.settings.pop("scene",None)
        self.size = size
        self.resources = {}
        self.counts = {}
        self.host = StudioPhongSettingsHost(chrome=cfg["chrome"],assets=cfg["assets"],
                      defaults=cfg["defaults"],modules=cfg["modules"],timeout=300)
        files = self.host.session.files
        code = Path(__file__).with_suffix(".mjs").read_bytes()
        def lookup(key):
            if key=="run.js":
                return code
            if key=="assets.json" and assets is not None:
                return assets
            return self.resources.get(key) or files(key)
        self.host.session.files = lookup

    def store(self,name,vertices,normals,materials):
        if not name.replace("-","").isalnum() or name in self.counts:
            raise ValueError("Use a distinct short part name")
        n = len(materials)
        if vertices.shape!=(n,3,3) or normals.shape!=vertices.shape or not n:
            raise ValueError("One normal per vertex and one material per triangle required")
        if not np.isfinite(vertices).all() or not np.isfinite(normals).all():
            raise ValueError("Nonfinite mesh")
        self.counts[name] = n
        self.resources[name+".bin"] = b"".join((np.asarray(vertices/self.unit,"<f4").tobytes(),
                np.asarray(normals,"<f4").tobytes(),np.asarray(materials,"<i4").tobytes()))

    def frame(self,placements,*,eye,target,fov,exposure=0.,f_stop=16.,replace_room=False):
        instances = []
        for name,R,t in placements:
            m = np.eye(4)
            m[:3,:3],m[:3,3] = R,np.array(t)/self.unit
            instances.append(dict(name=name,matrix=m.T.ravel().tolist()))
        width,height = self.size
        distance = float(np.linalg.norm(np.subtract(eye,target)))
        focal = 12./np.tan(np.radians(fov/2))
        self.settings["camera"] = dict(eye_m=(self.origin+eye).tolist(),target_m=(self.origin+target).tolist(),
             fov_degrees=fov,focus_distance_m=distance,aperture_radius_m=focal/(2000*f_stop),
             photographic=dict(lens="custom",focal_mm=focal,f_number=f_stop,focus_mm=distance*1000,back=dict(key="full_frame")))
        shot = dict(schema="turing.studio-agent-request.v1",operation="ray-payload",settings=self.settings)
        job = dict(width=width,height=height,exposure=exposure,instances=instances,shot=shot,replaceRoom=replace_room)
        result = self.host.session.run(job,300,"Studio Phong take")
        if not result.get("ok"):
            raise RuntimeError(result.get("error","Missing Studio receipt"))
        if result["triangles"]!=sum(self.counts[p[0]] for p in placements):
            raise RuntimeError("Incomplete Studio mesh")
        return base64.b64decode(result["png"],validate=True)

    def close(self):
        self.host.close()

