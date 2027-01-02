"""Five replaceable inserts for the common wheel. One installed at a time."""
import json
from pathlib import Path

from drone_laser_wheel import module, optical_assembly
from drone_reducer import Reducer
from drone_interferometer import UM, WHEEL_HEAD
from drone_relief import Relief
from dataclasses import replace

SCHEMA = "dark-studio-loadout-v1"
CATALOG = Path(__file__).with_name("five-line-loadout.json")


def wavelength(index):
    from camera_designer.studio_named_emitters import named_emitter
    e = module(index)[1]
    definition = e["inline_profile"] if "inline_profile" in e else named_emitter(e["profile"])[0]["definition"]
    return definition["spectral"]["center_um"]*UM


def cartridge(index,path=CATALOG):
    """Rebuild the prescription from storage and pair it with its physical detent."""
    from diagram_tuner import checked,insert_part
    packet = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if packet["schema"]!=SCHEMA or type(index) is not int or index not in range(5):
        raise ValueError("Choose a detent on the five-line wheel")
    entries = packet["entries"]
    if sorted(row["channel"] for row in entries)!=list(range(5)):
        raise ValueError("Supply exactly one drawing per detent")
    row, = (row for row in entries if row["channel"]==index)
    lam = wavelength(index)
    if row["wavelength_m"]!=lam:
        raise ValueError("The cartridge wavelength does not match the installed emitter")
    s = checked(row["settings"])
    if not s["insert"]:
        raise ValueError("The drawing is missing its corrector")
    lens = Reducer(bend=tuple(s["bend"]),relief=insert_part(s["insert"]))
    spec = replace(WHEEL_HEAD,snoot_bore_m=s["bore"]*UM)
    spacing = lens.spacing(lam)+s["trim"]*UM
    if row["spacing_m"]!=spacing:
        raise ValueError("Axial setting does not match this detent")
    return spec,lens,spacing


def install(index,path=CATALOG):
    spec,lens,spacing = cartridge(index,path)
    return optical_assembly(index,design=lens,spec=spec,spacing_m=spacing)


def pack(directory,destination):
    """Bundle the accepted line fits with the original calipers. Never store a bake."""
    directory = Path(directory)
    master = json.loads((directory/"joint-flat-90.json").read_text())
    entries = []
    for index in range(5):
        fit = json.loads((directory/f"line-{index}-spline.json").read_text())
        # Early uncoated drawings predate the film and seating fields.
        drawing = dict(Relief().drawing(),**fit["relief"])
        insert = {k:drawing[k] for k in ("heights_nm","form","front","rear","serial","shift_um")}
        if fit["wavelength_m"]!=wavelength(index) or fit["lens"]!="relief" or fit["face"]!="front":
            raise ValueError("Wrong fit for this cell")
        settings = dict(master["settings"],bend=fit["bend"],insert=insert)
        if fit["spacing_m"]!=Reducer(bend=tuple(fit["bend"])).spacing(fit["wavelength_m"])+settings["trim"]*UM:
            raise ValueError("The fit was made on a different reducer setting")
        entries.append(dict(channel=index,wavelength_m=fit["wavelength_m"],spacing_m=fit["spacing_m"],settings=settings))
    result = dict(schema=SCHEMA,calipers=dict(points_m=master["calipers"]["points_m"]),entries=entries)
    Path(destination).write_text(json.dumps(result,allow_nan=False,indent=2)+"\n",encoding="utf-8")
