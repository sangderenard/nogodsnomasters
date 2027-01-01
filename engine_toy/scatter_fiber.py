"""A one-shot detector frame over the studio's LC plant. Raw samples stay linear.

One fixed-size Bytes pin, as on other tensor links. A shutter publishes one
complete frame, then the idle packet. Labels are the actual wavelengths in
metres. A zero-power exposure and an unplugged fibre have different records.
"""
from dataclasses import asdict
import hashlib
import io
import struct
import os
from pathlib import Path

import numpy as np

import connector_bin as cbin
import pcb
from drone_scan import SIDE

BANDS = 3
PIXELS = SIDE*SIDE
WORDS = 2+BANDS*(1+2*PIXELS)
FRAME = pcb.Signal("f64",WORDS,1,2., "exposure, bands, metres, detector watts, contributing samples")
FRAME_BYTES = FRAME.stride*struct.calcsize(pcb.PACK[FRAME.element])
STATUS = pcb.Signal("bool",1024,1,2., "last received raster")
KIND = "lc-simplex"
SOURCE = "scatter-receiver"


def packet(exposure, sequence):
    """Pack only measured bands. Neither the illumination card nor the BVH crosses the link."""
    n = len(exposure.wavelengths_m)
    if not 1<=n<=BANDS or exposure.watts.shape!=(n,SIDE,SIDE) or exposure.samples.shape!=exposure.watts.shape:
        raise ValueError("One to three measured planes at detector resolution required")
    a = np.zeros(WORDS,dtype="<f8")
    a[:2] = sequence,n
    a[2:2+n] = exposure.wavelengths_m
    blocks = a[2+BANDS:].reshape(2,BANDS,SIDE,SIDE)
    blocks[0,:n],blocks[1,:n] = exposure.watts,exposure.samples
    raw = a.tobytes()
    unpack(raw)
    return raw


def unpack(raw):
    if len(raw)!=FRAME_BYTES:
        raise ValueError("Incomplete fibre frame")
    a = np.frombuffer(raw,dtype="<f8")
    if not np.isfinite(a).all() or not 1<=a[0]<2**53 or a[0]!=int(a[0]) or a[1] not in range(1,BANDS+1):
        raise ValueError("Invalid exposure number or band count")
    n = int(a[1])
    wave = a[2:2+BANDS]
    power,count = a[2+BANDS:].reshape(2,BANDS,SIDE,SIDE)
    if (np.any(wave[:n]<=0) or wave[n:].any() or power[n:].any() or count[n:].any()
            or (power<0).any() or (count<0).any() or (count>2**31-1).any() or (count!=np.floor(count)).any()
            or power[count==0].any()):
        raise ValueError("Invalid detector frame")
    return dict(sequence=int(a[0]),wavelengths_m=wave[:n],watts=power[:n],samples=count[:n].astype(np.int32))


def transmit(exposure):
    if exposure and any(exposure):
        unpack(exposure)
        return (exposure,)
    return (bytes(FRAME_BYTES),)


def archive(raster_in, published):
    """Server chip. No trigger, ray calls, polling, or moving reference to a later frame."""
    from dark_photo_server import _record, _replace
    if not raster_in or not any(raster_in):
        return (published,)
    try:
        frame = unpack(raster_in)
        disk = os.environ.get("DARK_PHOTO_DISK")
        if not disk:
            raise ValueError("the server has no disk")
        key = hashlib.sha256(raster_in).hexdigest()
        name = Path(disk)/"rasters"/(key+".npz")
        if not name.exists():
            name.parent.mkdir(parents=True,exist_ok=True)
            buf = io.BytesIO()
            np.savez(buf,**frame)
            _replace(name,buf.getvalue())
        message = dict(raster=key,sequence=frame["sequence"],side=SIDE,
                       wavelengths_nm=(frame["wavelengths_m"]*1e9).tolist(),raw="rasters/"+name.name)
    except (ValueError,OSError) as error:
        message = {"refused":str(error)}
    return (_record(message,STATUS.stride),)


def check(order,disk):
    key = order["raster"]
    if (not isinstance(key,str) or len(key)!=64 or any(c not in "0123456789abcdef" for c in key)
            or not (Path(disk)/"rasters"/(key+".npz")).is_file()):
        raise ValueError("No such detector exposure on the photo server")
    view = order.get("band","composite")
    with np.load(Path(disk)/"rasters"/(key+".npz"),allow_pickle=False) as data:
        if view!="composite" and (type(view) is not int or not 0<=view<len(data["wavelengths_m"])):
            raise ValueError("Choose composite or a zero-based detector band")
    return dict(raster=key,band=view)


def print_frame(disk,number,order):
    """Native pixels only. Common linear scaling, unchanged row order, no fill or resampling."""
    from PIL import Image
    folder = Path(disk)/"rasters"
    with np.load(folder/(order["raster"]+".npz"),allow_pickle=False) as frame:
        bands,watts = frame["wavelengths_m"],frame["watts"]
        scale = float(watts.max())
        level = np.rint(watts/scale*65535).astype(np.uint16) if scale else np.zeros_like(watts,dtype=np.uint16)
        if order["band"]=="composite":
            # A labelled false-colour preview. Long, middle and short bands go to R, G and B.
            image = np.zeros((SIDE,SIDE,3),np.uint8)
            for band,channel in zip(np.argsort(-bands),[0,1,2] if len(bands)==3 else [0,2]):
                image[:,:,channel] = np.rint(level[band]/257.).astype(np.uint8)
            if len(bands)==1:
                image[:,:,:] = image[:,:,:1]
        else:
            image = level[order["band"]]
        path = folder/f"order-{number:06d}-raster.png"
        Image.fromarray(image).save(path)
        return path.relative_to(disk).as_posix()


def _port(machine, name, at):
    parts = cbin.lc_adapter(f"{machine.identity}.{name}",at,(0.,0.,-1.),(0.,1.,0.),duplex=False,caps=False)
    parts[1].attributes.update(compute_fiber_port=name,compute_fiber_owner=machine.identity,face_normal=[0.,0.,-1.])
    machine.parts.extend(parts)
    return parts[1].identity


def fit_transmitter(machine):
    face = _port(machine,"raster_out",(-.148,0.,-.012))
    chip = pcb.Chip("readout","python",(pcb.Pin("exposure","in",FRAME),pcb.Pin("raster_out","out",FRAME)),
                    source="scatter_fiber:transmit")
    design = pcb.Machine(machine.identity,[pcb.Board("detector",[chip])],
                         [pcb.Connector("raster_out","readout.raster_out",face,KIND)])
    board = cbin._box(machine.identity+".readout",(-.151,-.0035,0.),(.018,.0008,.012),np.eye(3),
                      "fr4-laminate",role="circuit-board",pcb_machine=asdict(design))
    from light_table_parts import _contact
    machine.parts.append(board)
    detector = next(p for p in machine.parts if p.part_role=="optical-detector")
    # Keep the jack and serializer behind the backs of the 72.8 mm collimators.
    lead = cbin._tube(machine.identity+".flex",[np.asarray(detector.position)-[.0008,0.,0.],
        [-.131,0.,0.],[-.135,-.0035,0.]],.0009,"pvc-grey-light",role="detector-flex")
    machine.parts.append(lead)
    for tag,a,b in (("sensor",detector.identity,lead.identity),("board",lead.identity,board.identity),
                    ("lc",board.identity,face)):
        machine.lines.append(_contact(machine.identity+".seat_"+tag,a,b))
    return design


def fit_input(machine,controller):
    back = min(p.position[2]-p.half_extent_m[2] for p in machine.parts if p.attributes.get("hull")=="back-panel")
    y = next(p.position[1] for p in machine.parts if p.attributes.get("hull")=="back-panel")
    face = _port(machine,"raster_in",(-.155,y,back))
    chip = pcb.Chip("raster","python",(pcb.Pin("raster_in","in",FRAME),pcb.Pin("published","state",STATUS)),
                    source="scatter_fiber:archive",bus=("disk",))
    controller.boards[0].chips.append(chip)
    controller.connectors.append(pcb.Connector("raster_in","raster.raster_in",face,KIND))


def patch(document):
    """Resolve the two placed PCB jacks, then make the stock rack cable from the PCB plan."""
    from dark_photo_server import IDENTITY
    from house_compute import _rack_fiber_cords
    machines = [pcb.machine_from_record(n["pcb_machine"]) for n in document["nodes"]
                if n.get("pcb_machine",{}).get("name") in (SOURCE,IDENTITY)]
    bench = pcb.Bench(machines,[pcb.Cable(SOURCE+".raster_out",IDENTITY+".raster_in")])
    plan = pcb.plan(bench)
    cord = _rack_fiber_cords(document,plan.fifos,identity="raster_patch",title="Detector fibre",
                              contract="blank_compute_fifo")
    return bench,cord


def installed(document):
    """Read the cable actually present, including both LC plug mates. An empty socket has no route."""
    sockets = {n["identity"]:n for n in document["nodes"] if n.get("compute_fiber_port")}
    owners = {n["compute_fiber_owner"] for n in sockets.values() if n.get("compute_fiber_owner")}
    machines = [pcb.machine_from_record(n["pcb_machine"]) for n in document["nodes"]
                if n.get("pcb_machine",{}).get("name") in owners]
    cables = []
    for node in document["nodes"]:
        wire = node.get("blank_compute_fifo")
        if not wire or node.get("placement")!="raster_patch":
            continue
        mates = {n.get("connected_to") for n in document["nodes"] if n.get("service_connector")=="lc-plug"
                 and n.get("placement")==node["placement"] and n.get("service_cable")==node["service_cable"]}
        if not {wire["from"],wire["to"]} <= mates:
            continue
        refs = []
        for k in ("from","to"):
            port = sockets[wire[k]]
            refs.append(port["compute_fiber_owner"]+"."+port["compute_fiber_port"])
        cables.append(pcb.Cable(*refs,slots=wire["slots"],keep=wire["keep"]))
    bench = pcb.Bench(machines,cables)
    pcb.plan(bench)
    return bench
