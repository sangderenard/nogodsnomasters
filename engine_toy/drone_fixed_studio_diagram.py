"""Expose the revised head's hardware with the Dark Studio diagram camera."""
import base64
from io import BytesIO
from pathlib import Path
import sys

from PIL import Image

from camera_designer.beam_diagram import OverheadPlane
from camera_designer.light_bake_picture import drawn
from drone_fixed_exposure import CUTAWAY, bake_head
from drone_fixed_housing_mesh import geometry


OMIT = CUTAWAY | {"housing","rear-panel","cowl-face","window-divider",
                  "tube-bulkhead","focus-tube","focus-cell","reducer-cell",
                  "rear-cover","exit-snoot"}


def expose(folder):
    document = geometry()
    document["calibration_origin_m"] = [0.,0.,0.]
    document["nodes"] = [n for n in document["nodes"] if n["part_role"] not in
                         {"reticle-print","cowl-fastener","window-bezel"}]
    for node in document["nodes"]:
        if node["part_role"]=="emitter" and node["identity"].split('/')[0] in ("red","green","blue"):
            node["emitter"]["gain"] = 1.
        if "lathe_segments" in node:
            node["lathe_segments"] = min(node["lathe_segments"],32)
    bake = bake_head(folder/"hardware.lightbake",document,expected_sources=3,transport="fixed:3")
    views = {
        "front": OverheadPlane((-.222,.105),(-.055,.055),1080,"front"),
        "top": OverheadPlane((-.222,.105),(-.05,.05),1080,"top"),
        "correctors": OverheadPlane((-.104,-.073),(-.030,.030),740,"top"),
    }
    for name,view in views.items():
        bake.add_view(name,view)
        bake.surfaces(name,omit_roles=OMIT)
        pixels = drawn(bake,name,{}, {},parts=10.,outlines=1.5)
        Image.fromarray(pixels).save(folder/(name+".png"))


def publish(folder):
    page = Path(__file__).with_name("diagram_tuner.html")
    html = page.read_text(encoding="utf-8")
    for name in ("front","top","correctors"):
        path = folder/(name+".png")
        if not path.is_file():
            continue
        buffer = BytesIO(path.read_bytes())
        marker = f'<img id="studio-{name}" src="'
        before,after = html.split(marker,1)
        _,rest = after.split('"',1)
        asset = base64.b64encode(buffer.getvalue()).decode("ascii")
        html = before+marker+"data:image/png;base64,"+asset+'"'+rest
    page.write_text(html,encoding="utf-8")


if __name__=="__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True,parents=True)
    expose(folder)
    publish(folder)
