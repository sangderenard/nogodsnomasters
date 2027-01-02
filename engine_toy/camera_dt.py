"""Camera PCB time output and the light-table programmer's wired timing input.

A positive value is an authored interval in simulated seconds. A missing lead
cannot select camera time. No X-sync, video or shutter command shares this pin.
"""
from dataclasses import asdict
import math

import numpy as np

import connector_bin as cbin
import lab_instrument as lab
import pcb
from light_table_parts import _contact

DT = pcb.Signal("f64",1,1,60.,"camera interval (s)")
INSTRUMENT = "table-time"


def fit(machine,board,at,axis,up,*,output=True):
    """Seat the stock PCB BNC with its centre leg and all four screen legs."""
    part = machine.identity+".dt_sync"
    label = "DT OUT" if output else "DT IN"
    direction = "out" if output else "in"
    jack = lab.bnc_jack(machine.identity,"dt_sync",*at,axis,label=label,carries="dt_sync",flow=direction)
    parts = cbin.bnc_pcb_jack(part,at,axis,up)
    root = parts[0]
    root.ports = jack.ports
    root.attributes.update(control_label=label,carries="dt_sync",connector_flow=direction,
                           mount="pcb",pcb_board=board.identity,face_normal=list(axis))
    for p in parts:
        machine.parts.append(p)
        if p.part_role=="pcb-pin":
            p.attributes.update(pcb_net="dt_sync" if p.identity.endswith(".pin_1") else "GND")
        parent = board if p is root or p.part_role=="pcb-pin" else root
        machine.lines.append(_contact(p.identity+".seat",parent.identity,p.identity))


def accept(dt_sync):
    if not math.isfinite(dt_sync) or dt_sync<0:
        raise ValueError("Invalid camera interval")
    return (dt_sync,)


def fit_input(programmer):
    """A small board inside the programmer with its own timing input."""
    case = programmer.parts[0]
    x,y,z = -.14,.018,case.half_extent_m[2]
    chip = pcb.Chip("clock","python",(pcb.Pin("dt_sync","in",DT),pcb.Pin("interval","out",DT)),
                    source="camera_dt:accept")
    circuit = pcb.Machine(INSTRUMENT,[pcb.Board("sync",[chip])],
                          [pcb.Connector("dt_sync","clock.dt_sync",programmer.identity+".dt_sync","bnc")])
    board = cbin._box(programmer.identity+".timing",(x,y-.009,z-.015),(.013,.0008,.014),np.eye(3),
                      "fr4-laminate",role="circuit-board",pcb_machine=asdict(circuit))
    programmer.parts.append(board)
    programmer.lines.append(_contact(board.identity+".seat",case.identity,board.identity))
    fit(programmer,board,(x,y,z),(0.,0.,1.),(0.,1.,0.),output=False)


def _socket(doc,place,flow):
    jack, = (n for n in doc["nodes"] if n.get("placement")==place and n.get("carries")=="dt_sync"
             and n.get("connector_flow")==flow)
    pin, = (p for p in jack["ports"] if p["port_role"]=="bnc-centre")
    return jack,pin


def patch(doc,floor,source="receiver",target="programmer"):
    from bench_cables import bnc_cable
    from light_table_scene import Placement
    _,a = _socket(doc,source,"out")
    _,b = _socket(doc,target,"in")
    cable = bnc_cable("camera-sync",a,b,band="yellow",label="DT SYNC",floor_y=floor)
    return Placement("clock-lead",cable,(0.,0.,0.))


def installed(doc,source="receiver",target="programmer"):
    """Resolve the two *mated* jacks and actual coax edge before building a PCB FIFO."""
    machines,refs,ports = [],[],[]
    for place,flow in ((source,"out"),(target,"in")):
        jack,pin = _socket(doc,place,flow)
        board, = (n for n in doc["nodes"] if n.get("placement")==place and
                  n["identity"]==place+"/"+jack["pcb_board"])
        machine = pcb.machine_from_record(board["pcb_machine"])
        connector, = (c for c in machine.connectors if c.kind=="bnc" and place+"/"+c.part==jack["identity"])
        machines.append(machine)
        refs.append(machine.name+"."+connector.name)
        ports.append(pin["identity"])
    sockets = {n["identity"]:n.get("connected_to") for n in doc["nodes"] if n.get("part_role")=="bnc-plug"}
    cables = []
    for edge in doc["edges"]:
        if (edge.get("transport_domain")=="signal-electrical" and
                {sockets.get(edge["a"]),sockets.get(edge["b"])}==set(ports)
                and set(edge.get("connects",()))==set(ports)):
            cables.append(pcb.Cable(*refs))
    if len(cables)>1:
        raise ValueError("A timing jack cannot take two plugs")
    bench = pcb.Bench(machines,cables)
    pcb.plan(bench)
    return bench


def transfer(bench,interval_s):
    """Offline bench transaction through the same two chips as the timing cable."""
    fifo, = pcb.plan(bench).fifos
    source,jack,_ = pcb._connector(bench,fifo.writer)
    target,socket,_ = pcb._connector(bench,fifo.reader)
    fields = pcb.tick(source,{},{"readout.interval":interval_s},{})
    return pcb.tick(target,{},{socket.pin:fields[jack.pin]}, {})["clock.interval"]
