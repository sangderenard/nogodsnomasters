"""Unpowered Fabricator designs for the removable drone instrumentation cards.

The 8 analog channels stay separate all the way to JA. U9 is a monitor
alongside that header. The setpoint DACs never close an actuator loop.
"""
from functools import lru_cache

import board_layout as bl
from drone_avionics import _connect
from drone_carousel import Bay, CARD_HEIGHT_MM, CARD_WIDTH_MM, LOGIC_PINS
from drone_inventory import manifest, location, stations
from servo_card import card_parts

CHANNELS = tuple(f"{kind}{q}" for q in range(4) for kind in ("AX", "SH"))
LOAD_PINS = tuple(ch+s for ch in CHANNELS for s in ("+", "-")) + (
    "VCC", "LOGIC_RETURN", "EXC_SENSE+", "EXC_SENSE-")
LOADS = tuple(f"T{i:02d}" for i in range(1,11)) + ("DOCK",)
RET = "LOGIC_RETURN"
# Sense leads terminate separately on the service connector. Never use them
# as additional supply wires. VREF and buffered VCM are supplied externally.
MONITOR = ("CS_N","SCK","MOSI","MISO","VREF","VCM","EXC_SENSE+","EXC_SENSE-",RET,RET)
TAPS = (*CHANNELS, "VCM", RET)
DIGITAL = ("CS1_N","CS2_N","CS3_N","SCK","MOSI","LDAC_N","VREF",RET)
DEMAND = (*[f"SET{i}" for i in range(1,7)],"VREF",RET)


def orders():
    """Keep the original CPU, PID, drive and coil orders in their seats."""
    used = manifest()
    free = [i for i in range(1,25) if all(Bay("logic",i,s) not in used for s in (1,2))]
    return {**{tag: Bay("logic",i,1) for tag,i in zip(LOADS,free[:len(LOADS)],strict=True)},
            **{f"SET{k}": Bay("logic",i,2) for k,i in enumerate(free[:len(tuple(stations()))//2],1)}}


def interfaces():
    """One card pair per six axes. Preserve the PID and bridge pin order."""
    for bank,(control,drive) in enumerate(stations()):
        for i in range(3):
            yield dict(axis_index=bank*3+i, logic=location(control), power=location(drive),
                       set_card=f"SET{bank//2+1}", dac_pin=3*(bank%2)+i+1,
                       setpoint=3*i+1, feedback=3*i+2, request=3*i+3,
                       command=(2*i+1,2*i+2), winding=(2*i+1,2*i+2))


def design(kind):
    parts,nets,models = [],{},{}
    def add(ref,fp,label,pins,xy=None,ctype="header",edge="",value=None):
        parts.append(bl.Component(ref,fp,label,xy,kind=ctype,edge=edge))
        for i,net in enumerate(pins,1):
            _connect(nets,net,ref,i)
        if value is not None:
            models[ref] = {"value_si": value}
    def header(ref,pins,xy):
        add(ref,bl.idc(len(pins)),ref,pins,xy)
    def bypass(k,xy):
        add(f"C{k}",bl.disc(2.54),"100nF",("VCC",RET),xy,"capacitor",value=1e-7)
    add("E1",bl.edge_fingers(20),"LOGIC POWER",[LOGIC_PINS.get(i) for i in range(1,21)],ctype="",edge="bottom")
    packages = {name: int(pkg[4:]) for _,name,_,pkg in card_parts(8) if pkg.startswith("DIP-")}
    if kind == "load":
        # RG on 1/8. Signed differential inputs on 3/2 and REF on 5.
        header("JB",LOAD_PINS,(44.45,118.11))
        parts[-1].rot = 90.
        header("JA",TAPS,(46.99,39.37))
        parts[-1].rot = 90.
        header("JS",MONITOR,(46.99,17.78))
        parts[-1].rot = 90.
        for i,ch in enumerate(CHANNELS):
            x,y = 7.62+12.7*(i%4), 91.44-30.48*(i//4)
            rg = f"RG{i}."
            add(f"U{i+1}",bl.dip(8),"INA126",(rg+"1",ch+"-",ch+"+",RET,"VCM",ch,"VCC",rg+"2"),(x,y),"ic")
            parts[-1].rot = -90.
            add(f"R{i+1}",bl.axial(7.62),"200R",(rg+"1",rg+"2"),(x,y+7.62),"resistor",value=200.)
            bypass(i+1,(x,y-7.62))
        add("U9",bl.dip(packages["MCP3208"]),"MCP3208",
            (*CHANNELS,RET,"CS_N","MOSI","MISO","SCK",RET,"VREF","VCC"),(16.51,31.75),"ic")
        bypass(9,(16.51,16.51))
    elif kind == "setpoint":
        header("JS",DIGITAL,(6.35,125.73))
        parts[-1].rot = 90.
        header("JA",DEMAND,(6.35,104.14))
        parts[-1].rot = 90.
        for i in range(3):
            x,y = 26.67,90.17-i*31.75
            add(f"U{i+1}",bl.dip(packages["MCP4922"]),"MCP4922",
                ("VCC",None,f"CS{i+1}_N","SCK","MOSI",None,None,"LDAC_N","VCC",
                 DEMAND[2*i+1],"VREF",RET,"VREF",DEMAND[2*i]),(x,y),"ic")
            bypass(i+1,(x,y+11.43))
    else:
        raise ValueError(kind)
    return bl.Design("drone-"+kind,CARD_WIDTH_MM,CARD_HEIGHT_MM,parts,nets,
                     title=kind.upper(),rules="coarse-socket",component_models=models,
                     planes={RET:1,"VCC":2} if kind=="load" else {})


@lru_cache(maxsize=2)
def card(kind):
    job = Bay("logic",2,1 if kind=="load" else 2).fit(design(kind))
    if min(socket_margins(job).values()) < 0:
        raise ValueError(f"{kind} socket exceeds carousel clearance")
    return job



def socket_margins(job):
    """Check the actual mated IDC socket corners against this seat's wedge."""
    import itertools
    import numpy as np
    from connector_bin import ribbon_cable
    margins = {}
    h0,h1 = job.design.height_limit.top
    for c in job.design.components:
        if not c.footprint.name.startswith("IDC-Header"):
            continue
        angle = np.radians(c.rot)
        u = np.array([np.cos(angle),np.sin(angle),0.])
        n = np.array([0.,0.,1.])
        v = np.cross(n,u)
        p = np.array([*c.at,c.footprint.height])*.001
        socket = ribbon_cable("socket",p,p+.03*v,-u,pins=len(c.footprint.pads),
                              end_axes=([u,v,n],[u,v,n]))[0]
        offsets = np.array(list(itertools.product((-1,1),repeat=3))) * socket.half_extent_m
        corners = 1000.*(np.asarray(socket.position)+offsets@socket.attributes["box_axes"])
        margins[c.ref] = float(np.min(h0+(h1-h0)*corners[:,0]/job.design.width-corners[:,2]))
    return margins



def harness_revision(job,bay):
    """New artwork for a populated bay, never relabel an existing pickup."""
    from copy import deepcopy
    d = deepcopy(job.design)
    by_ref = {c.ref:c for c in d.components}
    x = 46.99 if bay.seat==1 else 6.35
    if "JLOAD" in by_ref:
        layout = {"JLOAD":109.22,"JCMD":127.}
    elif "J_DOCK" in by_ref:
        layout = {"J_PWR":104.14,"J_DOCK":127.}
    elif "J1" in by_ref and "R34" in by_ref:
        layout = {"J1":124.46}
        for end,y in (("3",106.68),("4",111.76)):
            r = by_ref[("R3" if bay.seat==1 else "R1")+end]
            r.at = (r.at[0],y)
    else:
        raise ValueError(f"No harness revision for {d.name}")
    for key,y in layout.items():
        by_ref[key].at = (x,y)
        by_ref[key].rot = 90.
    d.name += f"-loom-{bay.seat}"
    revision = bay.fit(d)
    if min(socket_margins(revision).values()) < 0:
        raise ValueError(f"Insufficient socket margin on {d.name}")
    return revision

