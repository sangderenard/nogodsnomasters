"""Fit the simultaneous projector, five readers and scientific finder into the survey socket."""
import numpy as np
from connector_bin import _lathe
from drone_five_projector import Projector
from drone_thruster_pack import _pose
from light_table_parts import _machine,_contact
from light_table_scene import Placement,compose
from modular_assembly import AssembledMachine
from scatter_ball import socket_parts,stationary_tail,RADIUS,GAP
from scatter_cluster import _seat,X,Y,Z
from scatter_fiber import SOURCE

# Projector X forward, socket Z forward. The full assembly moves about
# the collector, including the two mirrors, the windows and both wheels.
IN_SOCKET = np.column_stack((Z,Y,-X))


EXTERIOR = frozenset("""
    ball-socket mounting-flange spherical-shell retainer-screw reader-jacket
    reader-cover reducer-bulkhead collector-hood focus-barrel exit-snoot
    scan-bridge scanner-cheek scanner-clamp scanner-rim finder-bracket finder-sleeve
    wheel-carrier wheel-cover wheel-housing ring-standoff cowl-shoulder cowl-seat
    cowl-fastener window-divider cowl-face collar-stock mirror-block receiver-land
    shutter-shield index-bearing auxiliary-barrel accessory-barrel window-retainer
""".split())


def finish(doc):
    """Coat exterior components before assembly. Preserve substrate identity for impact and EM."""
    for part in doc["nodes"]:
        if part.get("part_role") in EXTERIOR:
            part["surface_coat"] = "tactical-olive"
    return doc


def package(bank,optics,*,projector=None,scan_deg=(0.,0.),wheels=("open","open"),protected=True,driven=True,stereo=True,marks="qr",mark_mm=500.,cap="bare",index="standard",route=None,closed=(),splitter="bare",common_um=0.,spacing_um=0.,trim_deg=(0.,0.,0.,0.)):
    part = projector or Projector(card_mm=50,focus_mm=5.5,cased=True,exit_mm=4.8)
    if not part.cased:
        raise ValueError("The socket grips the 37 mm reader jacket")
    nose = part.place(bank,scan_deg=scan_deg,finder=True,wheels=wheels,protected=protected,witness=False,driven=driven,stereo=stereo,marks=marks,mark_mm=mark_mm,cap=cap,index=index,route=route,closed=closed,splitter=splitter,common_um=common_um,spacing_um=spacing_um,trim_deg=trim_deg)
    def placement(name,doc):
        return Placement(name,AssembledMachine(name,name,"",doc),tuple(-np.array(bank["calibration_origin_m"])))
    return finish(compose([placement("head",nose),placement("reader",optics)]))


def seated(head,*,pitch=0.,yaw_deg=0.):
    outer,inner = _pose(pitch,yaw_deg)
    aim = outer@inner
    m = _machine(SOURCE,"Survey ball","Indexed crown, removable guard, fixed readout and sync tail.")
    socket,flange,ball = socket_parts(m,outer,aim,back=-.014,front=.013)
    jacket, = (n for n in head["nodes"] if n["part_role"]=="reader-jacket")
    radius = max(r for x,r in jacket["lathe_profile_m"])
    # Fit against the inner spherical surface behind the tilt ring.
    lip = np.linspace(-.009,-.007,17)
    profile = [(lip[0],radius),*zip(lip,np.sqrt((RADIUS-.0015)**2-lip**2)),
               (lip[-1],radius),(lip[0],radius)]
    land = _seat(m,_lathe("ball.saddle",np.zeros(3),aim@Z,profile,"aluminium",
                          role="reader-saddle",segments=80),ball)
    stationary_tail(m,flange,socket,aim,True)
    module = AssembledMachine("five","Fitted optical module","",head)
    doc = compose([Placement("body",m,(0.,0.,0.)),
                   Placement("survey",module,(0.,0.,0.),tuple(map(tuple,aim@IN_SOCKET)))])
    edge = _contact("survey.seat","body/"+land.identity,"survey/"+jacket["identity"])
    mount = _machine("seat","Reader mounting","Rigid jacket seat")
    mount.lines.append(edge)
    doc["edges"].extend(mount.build_graph()["edges"])
    doc.update(identity="five-line-survey-ball",aim_axis=(aim@Z).tolist(),pitch_deg=pitch,yaw_deg=yaw_deg,
               ball_diameter_m=2*RADIUS,seat_clearance_m=GAP,calibrated=False)
    return AssembledMachine(doc["identity"],m.label,m.note,finish(doc))
