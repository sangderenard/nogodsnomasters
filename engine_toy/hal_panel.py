"""HAL's open card shelf. A source is selected by its physical panel input."""
from dataclasses import asdict
import os
from pathlib import Path
import numpy as np
import cable_factory
import connector_bin as cbin
import pcb
import rest_chip
import netplan
import network
import print_labels
import server_parts
import synth_rack_parts
from light_table_parts import _machine
from light_table_scene import Placement
from room_parts import _box
from learning_rack import F64, TENSORS, CARRIER_API, CARRIER_SIZE, CARRIER_EDGE

NAME="hal-frames"
SOURCES=("video","control","geometry","ethernet","fiber")
LABELS=("VIDEO","ACTION","GEOM","ETH","FIBER","CLEAR")
PINOUT={**{i+1:name for i,name in enumerate(CARRIER_EDGE)},
        21:"FRAME_READY",22:"ACCEPT",23:"PRESENT",24:"ENABLE",25:"RETURN"}
BUS=pcb.Signal("i64",1,1,120.,"NN bus frame handle")
BUTTON=pcb.Signal("i64",1,1,120.,"relative button event")


def model_service_settings():
    """The HAL shelf's saved model storage and process configuration.

    Export from either the canonical workspace or its game authoring
    checkout. These are installation locations and an account key, not
    account credentials; selecting a model is a later explicit order.
    """
    workspace=Path(__file__).resolve().parents[1]
    if workspace.parent.name=="repo-cache":
        workspace=workspace.parent.parent
    workspace=Path(os.environ.get("NODUS_HAL_WORKSPACE",workspace)).resolve()
    state=workspace/"studio-game"/"data"/"hal"

    def path(key, default):
        value=Path(os.environ.get("NODUS_HAL_"+key,default))
        return (workspace/value).resolve().as_posix()

    state_directory=path("STATE_DIRECTORY",state)
    return {
        "python":path("PYTHON",workspace/"srv"/"python"/"python.exe"),
        "runner":path("RUNNER",workspace/"turing"/"examples"/"meowdoku"/"deploy"/"hermes_agent.py"),
        "llama":path("LLAMA",workspace/"srv"/"tools"/"llama-cpp"/"b12416"/"llama-server.exe"),
        "model_directory":path("MODEL_DIRECTORY",workspace/"srv"/"state"/"models"),
        "state_directory":state_directory,
        "hermes_home":path("HERMES_HOME",Path(state_directory)/"hermes"),
        "account":os.environ.get("NODUS_HAL_ACCOUNT","llama"),
        "device":os.environ.get("NODUS_HAL_DEVICE","CUDA0"),
        "port":int(os.environ.get("NODUS_HAL_PORT","11437")),
        "context":int(os.environ.get("NODUS_HAL_CONTEXT","8192")),
    }


def chip_carrier():
    """The same external connector as the training assembly, with one socketed product."""
    chip=pcb.Chip("nn","nodus",tuple(pcb.Pin(name,flow,signal) for name,flow,signal in CARRIER_API),
        source="learning_rack.burn_nn_chip",settings={"socket":"NN","edge":CARRIER_EDGE})
    return pcb.Machine("nn-single",[pcb.Board("main",[chip])],
        [pcb.Connector(name,"nn."+name,kind="card-edge") for name,_,_ in CARRIER_API])


def panel_board(manifest):
    pins=[pcb.Pin(s,"in",rest_chip.SIGNALS["i64"] if s=="ethernet" else BUS) for s in SOURCES]
    pins.extend([pcb.Pin("db25","out",BUS),pcb.Pin("sample","out",TENSORS),
                 pcb.Pin("prediction","in",TENSORS)])
    supply=pcb.Signal("i32",1,1,120.,"HAL supply record")
    pins.append(pcb.Pin("model_supply","out",supply))
    connectors=[pcb.Connector(s,"frame."+s,NAME+"."+s,"lc-duplex") for s in SOURCES if s!="ethernet"]
    connectors.append(pcb.Connector("net","phy.line",NAME+".net","rj45"))
    connectors.append(pcb.Connector("db25","frame.db25",NAME+".db25","db25"))
    lamps=[]
    traces=[]
    for index,key in enumerate((*SOURCES,"clear")):
        pins.append(pcb.Pin("select_"+key,"in",BUTTON))
        connectors.append(pcb.Connector("select_"+key,"frame.select_"+key,NAME+".key_"+key,"panel-control"))
        mode="rgb" if index%2==0 else "hsl"
        driver="led_"+key
        channels=tuple(pcb.Pin(channel,"in",F64) for channel in mode)
        lamps.append(pcb.Chip(driver,"nodus",channels,source="nodus.studio.hal.led",settings={"mode":mode}))
        for channel in mode:
            pin=driver+"_"+channel
            pins.append(pcb.Pin(pin,"out",F64))
            traces.append(pcb.Trace("frame."+pin,(driver+"."+channel,)))
    cpu=pcb.Chip("frame","nodus",tuple(pins),source="nodus.studio.hal.frame",
                 settings={"pinout":PINOUT,"key_order":SOURCES,"card_edge":CARRIER_EDGE})
    model=pcb.Chip("model_service","nodus",(
        pcb.Pin("supply","in",supply),
        pcb.Pin("model_order","in",pcb.Signal("i64",26,1,120.,"HAL model order")),
        pcb.Pin("model_status","out",pcb.Signal("i64",2,1,120.,"HAL model status"))),
        source="hal_model_service")
    traces.append(pcb.Trace("frame.model_supply",("model_service.supply",)))
    traces.append(pcb.Trace("rest.frames",("frame.ethernet",)))
    return pcb.Machine(NAME,[pcb.Board("main",[cpu,model,*lamps],traces),rest_chip.network_board(manifest)],
        connectors,ribbons=[pcb.Ribbon("nic_link","network","main",4,carries={"rest.frames":2},ground=(1,4),
                                        part=NAME+".nic_link")])


def db25(mesh, at):
    parts=cbin.dsub(mesh.identity+".db25",at,(0,0,-1),(0,1,0),shell="B",gender="female",mount="pcb",pinout=PINOUT)
    parts[0].attributes.update(hal_bus_jack=mesh.identity,control_label="NN BUS")
    mesh.parts.extend(parts)
    return parts[0]


def fit_resident(mesh):
    back=next(p for p in mesh.parts if p.attributes.get("hull")=="back-panel")
    y=back.position[1]
    db25(mesh,(-.108,y+.044,-.14))
    front=next(p for p in mesh.parts if p.attributes.get("hull")=="front-panel")
    z=front.position[2]+front.half_extent_m[2]
    mesh.parts.append(_box("resident.nn_mode",(-.162,y-.051,z),(-.125,y-.024,z+.012),
                       "led-lens-green-off",hal_key="mode",hal_mode="rgb"))
    mesh.parts.append(print_labels.decal("resident.nn_legend","NN CONTROL",(-.115,y-.039,z+.001),
                        (1,0,0),(0,0,1),.006,ink="pad-white"))
    board=next(p for p in mesh.parts if p.identity=="resident.main").attributes["pcb_machine"]
    board["boards"][0]["chips"][0]["pins"] += (asdict(pcb.Pin("nn_bus","in",BUS)),asdict(pcb.Pin("nn_mode","in",BUTTON)))
    board["connectors"].extend(asdict(pcb.Connector(key,"firmware."+key,part,kind)) for key,part,kind in
                              (("nn_bus","resident.db25","db25"),("nn_mode","resident.nn_mode","panel-control")))


def panel():
    mesh,(_,y),z=synth_rack_parts.rack_chassis(NAME,"HAL / FRAME BUS","Open NN carrier",units=3,
                                             depth=.20,cooling="passive")
    address=netplan.PortAddress(NAME,"net",network.mac(NAME+".net"),30,mode="static",ip="10.40.2.12",prefix=24)
    server_parts.fit_rj45(mesh,at=(.092,y-.022),serves="house.hal-frames",address=address,services=({
        "method":"PUT","path":"/frames","type":"i64","to":"frame.ethernet",
        "contract":"Resident tensor handle. Six float64 samples in row-major order.",
    },))
    mesh.parts.append(_box(NAME+".nic_link",(.063,y-.026,-.18),(.079,y-.024,-.143),
                           "pvc-grey-light",role="internal-ribbon"))
    # Retain the support pan, rail ears and powered inlet. No lid or rear closure.
    gone={p.identity for p in mesh.parts if p.attributes.get("hull") in
          ("wrapper","wrapper-flange","wrapper-screw","back-panel","shell-screw")}
    mesh.parts[:]=[p for p in mesh.parts if p.identity not in gone]
    mesh.lines[:]=[edge for edge in mesh.lines if edge.a not in gone and edge.b not in gone]
    # HAL starts with its rear rocker OFF: its boards have no supply, so its model service cannot be ordered to load.
    rocker=next(p for p in mesh.parts if p.attributes.get("power_switch"))
    rocker.attributes["control_position"]="OFF"
    front=next(p for p in mesh.parts if p.attributes.get("hull")=="front-panel")
    front.attributes["caseless"]=True
    front.attributes["rack"].pop("slides_m",None)
    design=panel_board(mesh.attributes["rest_manifest"])
    mesh.parts.append(_box(NAME+".main",(-.187,y-.046,z-.022),(.187,y+.046,z-.020),"fr4-laminate",
                      role="circuit-board",pcb_machine=asdict(design),hal_source_table=True,
                      hal_model_service=model_service_settings()))
    mesh.parts.append(_box(NAME+".mezzanine",(-.18,y-.033,-.20),(.127,y-.031,z-.023),
                      "fr4-laminate",role="circuit-board",nn_bus_pinout=PINOUT))
    db25(mesh,(-.139,y-.023,-.20))
    for j,k in enumerate(("video","control","geometry","fiber")):
        parts=cbin.lc_adapter(NAME+"."+k,(-.078+.038*j,y-.021,-.20),(0,0,-1),(0,1,0),duplex=True,caps=False)
        parts[0].attributes.update(hal_input=k,control_label=k.upper())
        mesh.parts.extend(parts)
    for i,k in enumerate((*SOURCES,"clear")):
        x=-.155+.062*i
        mesh.parts.append(_box(NAME+".key_"+k,(x-.019,y-.012,z+.001),(x+.019,y+.013,z+.011),
                               "led-lens-blue-off",hal_key=k,hal_mode="rgb" if i%2==0 else "hsl"))
        mesh.parts.append(print_labels.decal(NAME+".label_"+k,LABELS[i],(x-.018,y-.031,z+.001),
                          (1,0,0),(0,0,1),.005,ink="pad-white"))
    mesh.parts.append(print_labels.decal(NAME+".title","HAL   /   FRAME ORDER",(-.174,y+.035,z+.001),
                      (1,0,0),(0,0,1),.007,ink="pad-white"))
    w,d=CARRIER_SIZE
    mesh.parts.append(_box(NAME+".seat_bus",(-w/2,y+.006,.108),(w/2,y+.018,.122),"black-nylon",
                      hal_carrier=True,nn_edge=CARRIER_EDGE))
    # Component side up. The card's leading edge slides under the socket lip.
    mesh.parts.append(_box(NAME+".card_bus",(-w/2,y+.012,.113-d),(w/2,y+.014,.113),"fr4-laminate",
                      role="circuit-board",pcb_machine=asdict(chip_carrier()),nn_edge=CARRIER_EDGE))
    for i,key in enumerate(CARRIER_EDGE):
        x=(i-9.5)*.00254
        mesh.parts.append(_box(f"{NAME}.card_bus.pad{i}",(x-.0008,y+.014,.101),
            (x+.0008,y+.0143,.115),"brass",role="card-contact",edge_signal=key))
    import ic_parts
    parts,seat=ic_parts.zif(NAME+".socket",(-.062,y+.014,-.123),(1.,0.,0.),(0.,1.,0.),pins=24,locked=False)
    chip=ic_parts.dip(NAME+".chip",ic_parts.seat_at(seat,ic_parts.ROW_DIP_PINS),(1.,0.,0.),(0.,1.,0.),
                     pins=ic_parts.ROW_DIP_PINS,marking="NN")
    parts[0].attributes["exposed_chip_socket"]={"board":NAME+".card_bus","chip":NAME+".chip","label":"HAL NN chip"}
    chip[0].attributes["hal_chip"]=True
    mesh.parts.extend((*parts,*chip))
    return mesh


def harness(doc):
    ends={n["hal_bus_jack"]:n for n in doc["nodes"] if n.get("hal_bus_jack")}
    a,b=(np.asarray(ends[k]["reference_position"]) for k in (NAME,"resident"))
    out=(0.,0.,-1.)
    cable=cable_factory.db25_snake("hal-link",a,out,b,out,route=[a+(0,0,-.11),b+(0,0,-.11)],
          a_port=ends[NAME]["identity"],b_port=ends["resident"]["identity"],pinout=PINOUT)
    m=_machine("hal-link","HAL DB-25","NN card data bus")
    m.parts.extend(cable.parts)
    m.parts[-1].attributes["hal_link"]=True
    return Placement("hal_link",m,(0,0,0))

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("hal", ('hal-frames', 'hal-link'), make="Studio", version="1", lot="chassis-sheet-1",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])
